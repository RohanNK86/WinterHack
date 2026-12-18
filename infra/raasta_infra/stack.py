"""Raasta on AWS, one stack, region ap-south-1 (Mumbai).

Owner: Rohan writes/extends, Subhash deploys (`cdk deploy -c demo=true`).
Every service here has one job; docs/BLUEPRINT_v2.md section 3 explains each.
"""

from __future__ import annotations

import re
from pathlib import Path

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_apigatewayv2 as apigw,
    aws_apigatewayv2_authorizers as authorizers,
    aws_apigatewayv2_integrations as integrations,
    aws_bedrock as bedrock,
    aws_cloudwatch as cw,
    aws_cognito as cognito,
    aws_dynamodb as ddb,
    aws_events as events,
    aws_events_targets as targets,
    aws_iam as iam,
    aws_lambda as lambda_,
    aws_location as location,
    aws_logs as logs,
    aws_s3 as s3,
    aws_scheduler as scheduler,
    aws_secretsmanager as secrets,
    aws_sns as sns,
    aws_stepfunctions as sfn,
    aws_verifiedpermissions as avp,
)
from constructs import Construct

ROOT = Path(__file__).resolve().parents[2]
LAMBDA_BUILD = ROOT / "backend" / "build" / "lambda"   # scripts/build_lambda.sh
POLICY_DIR = ROOT / "policies"


class RaastaStack(Stack):
    def __init__(self, scope: Construct, cid: str, **kwargs) -> None:
        super().__init__(scope, cid, **kwargs)
        demo = self.node.try_get_context("demo") in (True, "true")
        web_origin = (self.node.try_get_context("webOrigin") or "http://localhost:3000").rstrip("/")
        cors_origins = list(dict.fromkeys([web_origin, "http://localhost:3000"]))
        budget_email = self.node.try_get_context("budgetEmail")
        authz_engine = self.node.try_get_context("authzEngine") or "avp"
        if authz_engine not in ("local", "avp"):
            raise ValueError("authzEngine must be local or avp")

        # ---------------------------------------------------------------- data
        table = ddb.Table(
            self, "RaastaTable",
            table_name="RaastaTable",
            partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
            billing_mode=ddb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery_specification=ddb.PointInTimeRecoverySpecification(point_in_time_recovery_enabled=True),
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY if demo else RemovalPolicy.RETAIN,
        )
        table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=ddb.Attribute(name="GSI1PK", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="GSI1SK", type=ddb.AttributeType.STRING),
        )

        audio = s3.Bucket(
            self, "AudioBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            lifecycle_rules=[s3.LifecycleRule(prefix="saathi/", expiration=Duration.days(30))],
            cors=[s3.CorsRule(allowed_methods=[s3.HttpMethods.PUT, s3.HttpMethods.GET], allowed_origins=[web_origin], allowed_headers=["*"])],
            removal_policy=RemovalPolicy.DESTROY if demo else RemovalPolicy.RETAIN,
            auto_delete_objects=demo,
        )

        runtime_secret = secrets.Secret(
            self, "RuntimeSecret",
            secret_name="raasta/runtime",
            description="twilio_account_sid, twilio_auth_token, twilio_from_number, device_key, sim_key. Subhash fills these.",
        )

        alerts = sns.Topic(self, "AlertsTopic", topic_name="raasta-alerts")
        bus = events.EventBus(self, "Bus", event_bus_name="raasta")

        # ---------------------------------------------------------------- Amazon Location Service
        geofences = location.CfnGeofenceCollection(self, "Geofences", collection_name="raasta-geofences")
        tracker = location.CfnTracker(self, "Tracker", tracker_name="raasta-tracker", position_filtering="AccuracyBased",
                                      event_bridge_enabled=True)
        location.CfnTrackerConsumer(self, "TrackerConsumer", tracker_name=tracker.tracker_name,
                                    consumer_arn=geofences.attr_arn).node.add_dependency(tracker)
        places = location.CfnPlaceIndex(self, "Places", index_name="raasta-places", data_source="Here")
        routes = location.CfnRouteCalculator(self, "Routes", calculator_name="raasta-routes", data_source="Here")
        maps_key = location.CfnAPIKey(
            self, "MapsKey", key_name="raasta-web-maps", no_expiry=True,
            # Needed when the allowed websites change on a key used in the last 7 days.
            force_update=True,
            restrictions=location.CfnAPIKey.ApiKeyRestrictionsProperty(
                allow_actions=["geo-maps:GetStaticMap", "geo-maps:GetTile"],
                allow_resources=[f"arn:aws:geo-maps:{self.region}::provider/default"],
                allow_referers=[f"{origin}/*" for origin in cors_origins],
            ),
        )

        # ---------------------------------------------------------------- Cedar in Amazon Verified Permissions
        # Free-plan deployments use the same Cedar files through cedarpy inside Lambda.
        policy_store = None
        if authz_engine == "avp":
            policy_store = avp.CfnPolicyStore(
                self, "PolicyStore",
                validation_settings=avp.CfnPolicyStore.ValidationSettingsProperty(mode="OFF"),  # validated in CI
                description="Raasta ConsentGuard: same policies as policies/*.cedar",
            )
            for f in sorted(POLICY_DIR.glob("*.cedar")):
                statement = re.sub(r"^@id\([^)]*\)\s*$", "", f.read_text(), flags=re.M)
                avp.CfnPolicy(
                    self, f"Policy{f.stem.split('_')[0]}",
                    policy_store_id=policy_store.attr_policy_store_id,
                    definition=avp.CfnPolicy.PolicyDefinitionProperty(
                        static=avp.CfnPolicy.StaticPolicyDefinitionProperty(statement=statement, description=f.stem),
                    ),
                )

        # ---------------------------------------------------------------- Bedrock Guardrail for Saathi
        guardrail = bedrock.CfnGuardrail(
            self, "SaathiGuardrail",
            name="raasta-saathi",
            blocked_input_messaging="Papa, yeh main nahi bata sakta. Priya se poochte hain.",
            blocked_outputs_messaging="Pakka nahi pata, Priya se poochte hain.",
            contextual_grounding_policy_config=bedrock.CfnGuardrail.ContextualGroundingPolicyConfigProperty(
                filters_config=[
                    bedrock.CfnGuardrail.ContextualGroundingFilterConfigProperty(type="GROUNDING", threshold=0.75),
                    bedrock.CfnGuardrail.ContextualGroundingFilterConfigProperty(type="RELEVANCE", threshold=0.5),
                ]
            ),
            topic_policy_config=bedrock.CfnGuardrail.TopicPolicyConfigProperty(topics_config=[
                bedrock.CfnGuardrail.TopicConfigProperty(
                    name="MedicalAdvice", type="DENY",
                    definition="Advice about medicines, doses, diagnoses or treatment.",
                    examples=["Kya main do goli le loon?", "Should I stop my BP medicine?"],
                ),
            ]),
        )

        # ---------------------------------------------------------------- Cognito
        pool = cognito.UserPool(
            self, "Users", user_pool_name="raasta-users", self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True, username=True),
            removal_policy=RemovalPolicy.DESTROY if demo else RemovalPolicy.RETAIN,
        )
        for g in ("family", "familyadmin", "neighbour", "guard"):
            cognito.CfnUserPoolGroup(self, f"Group{g}", user_pool_id=pool.user_pool_id, group_name=g)
        web_client = pool.add_client("WebClient", auth_flows=cognito.AuthFlow(user_srp=True, user_password=True))

        # ---------------------------------------------------------------- Lambdas
        env = {
            "TABLE_NAME": table.table_name,
            "TRACKER_NAME": tracker.tracker_name,
            "GEOFENCE_COLLECTION": geofences.collection_name,
            "PLACE_INDEX": places.index_name,
            "ROUTE_CALCULATOR": routes.calculator_name,
            "EVENT_BUS": bus.event_bus_name,
            "AUDIO_BUCKET": audio.bucket_name,
            "SNS_TOPIC_ARN": alerts.topic_arn,
            "SECRETS_ID": runtime_secret.secret_name,
            "AUTHZ_ENGINE": authz_engine,
            "BEDROCK_MODEL_ID": self.node.try_get_context("bedrockModelId") or "global.amazon.nova-2-lite-v1:0",
            "BEDROCK_GUARDRAIL_ID": guardrail.attr_guardrail_id,
            "BEDROCK_GUARDRAIL_VERSION": "DRAFT",
            "LLM_PROVIDER": self.node.try_get_context("llmProvider") or "bedrock",
            "ANTHROPIC_MODEL_ID": self.node.try_get_context("anthropicModelId") or "claude-haiku-5-5",
            "ANTHROPIC_MODEL_ID": self.node.try_get_context("anthropicModelId") or "claude-haiku-5-5",
            "POLLY_VOICE": "Kajal",
            "TRANSCRIBE_LANG": "hi-IN",
            "DEMO_MODE": "true" if demo else "false",
            "VOICE_FAKE": str(self.node.try_get_context("voiceFake") or "true").lower(),
            "PUSH_FAKE": str(self.node.try_get_context("pushFake") or "true").lower(),
            "USE_MOCKS": self.node.try_get_context("useMocks") or "false",
            "CORS_ORIGINS": ",".join(cors_origins),
            "RAASTA_POLICY_DIR": "/var/task/policies",
            "RAASTA_MOCK_DIR": "/var/task/contracts/mocks",
            "POWERTOOLS_SERVICE_NAME": "raasta",
        }
        if policy_store is not None:
            env["AVP_POLICY_STORE_ID"] = policy_store.attr_policy_store_id
        code = lambda_.Code.from_asset(str(LAMBDA_BUILD))

        def fn(name: str, handler: str, timeout: int = 29, memory: int = 512) -> lambda_.Function:
            return lambda_.Function(
                self, name, function_name=f"raasta-{name.lower()}",
                runtime=lambda_.Runtime.PYTHON_3_12, architecture=lambda_.Architecture.ARM_64,
                handler=handler, code=code, timeout=Duration.seconds(timeout), memory_size=memory,
                environment=env, tracing=lambda_.Tracing.ACTIVE,
                log_group=logs.LogGroup(self, f"{name}Logs", log_group_name=f"/raasta/{name.lower()}",
                                        retention=logs.RetentionDays.TWO_WEEKS, removal_policy=RemovalPolicy.DESTROY),
            )

        api_fn = fn("Api", "raasta.api.handler", timeout=29, memory=1024)
        geofence_fn = fn("GeofenceEvent", "raasta.handlers.geofence_event.handler")
        notify_fn = fn("EscalationNotify", "raasta.handlers.escalation_notify.handler")
        weather_fn = fn("WeatherTick", "raasta.handlers.weather_tick.handler")
        report_fn = fn("WeeklyReport", "raasta.handlers.weekly_report.handler", timeout=120)
        all_fns = [api_fn, geofence_fn, notify_fn, weather_fn, report_fn]

        for f in all_fns:
            table.grant_read_write_data(f)
            audio.grant_read_write(f)
            runtime_secret.grant_read(f)
            alerts.grant_publish(f)
            bus.grant_put_events_to(f)
            if policy_store is not None:
                f.add_to_role_policy(iam.PolicyStatement(
                    actions=["verifiedpermissions:IsAuthorized"],
                    resources=[policy_store.attr_arn]))
            f.add_to_role_policy(iam.PolicyStatement(
                actions=["geo:BatchUpdateDevicePosition", "geo:GetDevicePosition", "geo:GetDevicePositionHistory",
                         "geo:BatchEvaluateGeofences", "geo:GetGeofence", "geo:PutGeofence", "geo:ListGeofences",
                         "geo:SearchPlaceIndexForPosition", "geo:CalculateRoute"],
                resources=[tracker.attr_arn, geofences.attr_arn, places.attr_arn, routes.attr_arn]))
            f.add_to_role_policy(iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream", "bedrock:Converse",
                         "bedrock:ConverseStream", "bedrock:ApplyGuardrail"],
                resources=["*"]))  # global inference profile routes across regions; tighten after G1 confirms model
            f.add_to_role_policy(iam.PolicyStatement(
                actions=["polly:SynthesizeSpeech", "transcribe:StartStreamTranscription",
                         "transcribe:StartTranscriptionJob", "transcribe:GetTranscriptionJob",
                         "ses:SendEmail", "sns:Publish"],
                resources=["*"]))

        # ---------------------------------------------------------------- Step Functions escalation
        machine = sfn.StateMachine(
            self, "Escalation", state_machine_name="raasta-escalation",
            definition_body=sfn.DefinitionBody.from_file(str(ROOT / "infra" / "statemachine" / "escalation.asl.json")),
            definition_substitutions={
                "NotifyFunctionArn": notify_fn.function_arn,
                "AskPapaTimeout": "45" if demo else "180",
                "StageTimeout": "45" if demo else "180",
                "OnTheWayTimeout": "90" if demo else "900",
                "RepeatTimeout": "60" if demo else "300",
            },
            tracing_enabled=True,
            logs=sfn.LogOptions(destination=logs.LogGroup(self, "EscalationLogs", log_group_name="/raasta/escalation",
                                                          retention=logs.RetentionDays.TWO_WEEKS,
                                                          removal_policy=RemovalPolicy.DESTROY),
                                level=sfn.LogLevel.ALL),
        )
        notify_fn.grant_invoke(machine)
        # ARN from the fixed name (not machine.state_machine_arn) to avoid a function <-> machine cycle.
        machine_arn = f"arn:aws:states:{self.region}:{self.account}:stateMachine:raasta-escalation"
        for f in all_fns:
            f.add_to_role_policy(iam.PolicyStatement(
                actions=["states:SendTaskSuccess", "states:SendTaskFailure", "states:SendTaskHeartbeat"],
                resources=["*"]))  # task-token APIs do not support resource-level permissions
            f.add_to_role_policy(iam.PolicyStatement(
                actions=["states:StartExecution", "states:DescribeExecution", "states:StopExecution"],
                resources=[machine_arn, f"arn:aws:states:{self.region}:{self.account}:execution:raasta-escalation:*"]))
            f.add_environment("STATE_MACHINE_ARN", machine_arn)

        # ---------------------------------------------------------------- EventBridge wiring
        events.Rule(
            self, "GeofenceEvents",
            event_pattern=events.EventPattern(source=["aws.geo"], detail_type=["Location Geofence Event"],
                                              resources=[geofences.attr_arn]),
            targets=[targets.LambdaFunction(geofence_fn)],
        )
        events.Rule(
            self, "StartEscalation", event_bus=bus,
            event_pattern=events.EventPattern(source=["raasta"], detail_type=["Raasta.RiskAction"],
                                              detail={"action": ["ASK_PAPA"]}),
            targets=[targets.LambdaFunction(notify_fn)],  # deterministic execution name deduplicates bus retries
        )

        # ---------------------------------------------------------------- EventBridge Scheduler
        sched_role = iam.Role(self, "SchedulerRole", assumed_by=iam.ServicePrincipal("scheduler.amazonaws.com"))
        weather_fn.grant_invoke(sched_role)
        report_fn.grant_invoke(sched_role)
        geofence_fn.grant_invoke(sched_role)
        scheduler.CfnSchedule(
            self, "SignalEveryMinute", schedule_expression="rate(1 minute)",
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF"),
            target=scheduler.CfnSchedule.TargetProperty(arn=geofence_fn.function_arn, role_arn=sched_role.role_arn,
                                                       input='{"signal_tick":true}'),
        )
        scheduler.CfnSchedule(
            self, "WeatherEvery5Min", schedule_expression="rate(5 minutes)",
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF"),
            target=scheduler.CfnSchedule.TargetProperty(arn=weather_fn.function_arn, role_arn=sched_role.role_arn),
        )
        scheduler.CfnSchedule(
            self, "WeeklyReportSchedule", schedule_expression="cron(0 9 ? * SUN *)", schedule_expression_timezone="Asia/Kolkata",
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF"),
            target=scheduler.CfnSchedule.TargetProperty(arn=report_fn.function_arn, role_arn=sched_role.role_arn),
        )

        # ---------------------------------------------------------------- API Gateway HTTP API
        jwt = authorizers.HttpJwtAuthorizer(
            "CognitoJwt", f"https://cognito-idp.{self.region}.amazonaws.com/{pool.user_pool_id}",
            jwt_audience=[web_client.user_pool_client_id],
        )
        integ = integrations.HttpLambdaIntegration("ApiInteg", api_fn)
        http = apigw.HttpApi(
            self, "HttpApi", api_name="raasta",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=cors_origins,
                allow_methods=[apigw.CorsHttpMethod.ANY], allow_headers=["authorization", "content-type"]),
            default_authorizer=jwt, default_integration=integ,
        )
        public_routes = [
            ("/health", apigw.HttpMethod.GET), ("/gps/ping", apigw.HttpMethod.POST), ("/sim/ping", apigw.HttpMethod.POST),
            ("/sim/status", apigw.HttpMethod.GET),
            ("/saathi/ask", apigw.HttpMethod.POST), ("/push/subscribe", apigw.HttpMethod.POST), ("/saathi/callback", apigw.HttpMethod.POST),
            ("/twilio/voice/{flow}", apigw.HttpMethod.POST),
        ]
        simulator_routes = []
        for path, method in public_routes:  # these check a device key / Twilio signature in code
            created_routes = http.add_routes(
                path=path, methods=[method], integration=integ, authorizer=apigw.HttpNoneAuthorizer()
            )
            if path == "/sim/ping":
                simulator_routes.extend(created_routes)
        # Browsers send CORS preflights without an Authorization header. Without an explicit
        # unauthenticated OPTIONS route the default JWT authorizer answers them with 401.
        http.add_routes(
            path="/{proxy+}", methods=[apigw.HttpMethod.OPTIONS], integration=integ,
            authorizer=apigw.HttpNoneAuthorizer(),
        )
        stage = http.default_stage.node.default_child
        # RouteSettings uses a literal key, so CloudFormation cannot infer this dependency.
        # API Gateway requires the route to exist before applying its stage throttle.
        stage.node.add_dependency(*simulator_routes)
        stage.add_property_override("DefaultRouteSettings", {"ThrottlingBurstLimit": 20, "ThrottlingRateLimit": 10})
        stage.add_property_override("RouteSettings", {"POST /sim/ping": {"ThrottlingBurstLimit": 5, "ThrottlingRateLimit": 5}})

        # ---------------------------------------------------------------- Twilio webhook URLs and signatures
        for f in (api_fn, notify_fn):
            f.add_environment("PUBLIC_BASE_URL", http.api_endpoint)

        # ---------------------------------------------------------------- ops (Subhash extends)
        dash = cw.Dashboard(self, "Dashboard", dashboard_name="raasta")
        dash.add_widgets(
            cw.GraphWidget(title="Lambda errors", left=[f.metric_errors() for f in all_fns]),
            cw.GraphWidget(title="Escalations", left=[machine.metric_started(), machine.metric_succeeded(), machine.metric_failed()]),
            cw.GraphWidget(title="API latency p95", left=[api_fn.metric_duration(statistic="p95")]),
        )
        for f in all_fns:
            cw.Alarm(self, f"{f.node.id}Errors", metric=f.metric_errors(period=Duration.minutes(5)), threshold=1,
                     evaluation_periods=1, treat_missing_data=cw.TreatMissingData.NOT_BREACHING)
        if budget_email:
            from aws_cdk import aws_budgets as budgets
            budgets.CfnBudget(self, "Budget", budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST", time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=50, unit="USD")),
                notifications_with_subscribers=[budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        comparison_operator="GREATER_THAN", notification_type="ACTUAL", threshold=80),
                    subscribers=[budgets.CfnBudget.SubscriberProperty(address=budget_email, subscription_type="EMAIL")])])

        # ---------------------------------------------------------------- outputs -> docs/STATUS.md
        outputs = {
            "ApiUrl": http.api_endpoint, "UserPoolId": pool.user_pool_id, "UserPoolClientId": web_client.user_pool_client_id,
            "TableName": table.table_name, "AudioBucket": audio.bucket_name, "StateMachineArn": machine.state_machine_arn,
            "AuthzEngine": authz_engine, "GuardrailId": guardrail.attr_guardrail_id,
            "MapsApiKeyName": maps_key.key_name, "TrackerName": tracker.tracker_name, "EventBus": bus.event_bus_name,
        }
        if policy_store is not None:
            outputs["PolicyStoreId"] = policy_store.attr_policy_store_id
        for k, v in outputs.items():
            CfnOutput(self, f"Out{k}", value=v, key=k)
