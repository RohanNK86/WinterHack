"""Check the synthesized service configuration against deployment origin constraints."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aws_cdk as cdk
from aws_cdk.assertions import Template

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from raasta_infra.stack import RaastaStack


class CorsTests(unittest.TestCase):
    def synthesize(self, web_origin=None, authz_engine=None):
        context = {"aws:cdk:asset-staging": False}
        if web_origin is not None:
            context["webOrigin"] = web_origin
        if authz_engine is not None:
            context["authzEngine"] = authz_engine
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "lambda"
            bundle.mkdir()
            (bundle / "placeholder.py").write_text("# Synthesis test asset\n", encoding="utf-8")
            app = cdk.App(context=context, outdir=str(root / "cdk.out"))
            with patch("raasta_infra.stack.LAMBDA_BUILD", bundle):
                stack = RaastaStack(
                    app, "Raasta", env=cdk.Environment(account="111122223333", region="ap-south-1")
                )
                return Template.from_stack(stack)

    def assert_origins(self, template, expected):
        template.has_resource_properties("AWS::ApiGatewayV2::Api", {"CorsConfiguration": {"AllowOrigins": expected}})
        template.has_resource_properties(
            "AWS::Location::APIKey", {"Restrictions": {"AllowReferers": [f"{origin}/*" for origin in expected]}}
        )
        functions = template.find_resources("AWS::Lambda::Function")
        application_functions = [
            resource for resource in functions.values()
            if "CORS_ORIGINS" in resource["Properties"].get("Environment", {}).get("Variables", {})
        ]
        self.assertEqual(len(application_functions), 5)
        for function in application_functions:
            self.assertEqual(function["Properties"]["Environment"]["Variables"]["CORS_ORIGINS"], ",".join(expected))

    def test_default_and_explicit_localhost_have_no_duplicate_origins(self):
        for origin in (None, "http://localhost:3000", "http://localhost:3000/"):
            with self.subTest(web_origin=origin):
                self.assert_origins(self.synthesize(origin), ["http://localhost:3000"])

    def test_hosted_app_keeps_local_development_origin(self):
        self.assert_origins(
            self.synthesize("https://main.example.amplifyapp.com/"),
            ["https://main.example.amplifyapp.com", "http://localhost:3000"],
        )

    def test_local_cedar_mode_omits_managed_verified_permissions(self):
        template = self.synthesize(authz_engine="local")
        template.resource_count_is("AWS::VerifiedPermissions::PolicyStore", 0)
        template.resource_count_is("AWS::VerifiedPermissions::Policy", 0)
        application_environments = [
            resource["Properties"]["Environment"]["Variables"]
            for resource in template.find_resources("AWS::Lambda::Function").values()
            if "AUTHZ_ENGINE" in resource["Properties"].get("Environment", {}).get("Variables", {})
        ]
        self.assertEqual(len(application_environments), 5)
        for environment in application_environments:
            self.assertEqual(environment["AUTHZ_ENGINE"], "local")
            self.assertEqual(environment["RAASTA_POLICY_DIR"], "/var/task/policies")
            self.assertNotIn("AVP_POLICY_STORE_ID", environment)
        for policy in template.find_resources("AWS::IAM::Policy").values():
            self.assertNotIn("verifiedpermissions:IsAuthorized", str(policy))
        self.assertNotIn("PolicyStoreId", template.to_json()["Outputs"])

    def test_default_mode_keeps_managed_verified_permissions(self):
        template = self.synthesize()
        template.resource_count_is("AWS::VerifiedPermissions::PolicyStore", 1)
        self.assertTrue(template.find_resources("AWS::VerifiedPermissions::Policy"))
        self.assertIn("PolicyStoreId", template.to_json()["Outputs"])

    def test_unknown_authorization_engine_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "authzEngine must be local or avp"):
            self.synthesize(authz_engine="disabled")

    def test_stage_waits_for_routes_with_route_specific_settings(self):
        for engine in ("local", "avp"):
            with self.subTest(authz_engine=engine):
                resources = self.synthesize(authz_engine=engine).to_json()["Resources"]
                routes = {
                    resource["Properties"]["RouteKey"]: (logical_id, resource)
                    for logical_id, resource in resources.items()
                    if resource["Type"] == "AWS::ApiGatewayV2::Route"
                }
                for stage in resources.values():
                    if stage["Type"] != "AWS::ApiGatewayV2::Stage":
                        continue
                    settings = stage["Properties"].get("RouteSettings", {})
                    self.assertEqual(settings["POST /sim/ping"]["ThrottlingRateLimit"], 5)
                    for route_key in settings:
                        route_id, route = routes[route_key]
                        self.assertEqual(stage["Properties"]["ApiId"], route["Properties"]["ApiId"])
                        self.assertIn(route_id, stage.get("DependsOn", []))

    def test_preflight_route_is_not_behind_the_jwt_authorizer(self):
        routes = self.synthesize().find_resources(
            "AWS::ApiGatewayV2::Route", {"Properties": {"RouteKey": "OPTIONS /{proxy+}"}}
        )
        self.assertEqual(len(routes), 1)
        self.assertEqual(next(iter(routes.values()))["Properties"]["AuthorizationType"], "NONE")

    def test_maps_key_allows_referer_updates_while_in_use(self):
        self.synthesize().has_resource_properties("AWS::Location::APIKey", {"ForceUpdate": True})

    def test_grounding_threshold_allows_near_verbatim_hinglish_answers(self):
        guardrails = self.synthesize().find_resources("AWS::Bedrock::Guardrail")
        filters = next(iter(guardrails.values()))["Properties"]["ContextualGroundingPolicyConfig"]["FiltersConfig"]
        grounding = next(f for f in filters if f["Type"] == "GROUNDING")
        self.assertEqual(grounding["Threshold"], 0.65)


if __name__ == "__main__":
    unittest.main()
