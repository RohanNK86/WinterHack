#!/usr/bin/env python3
import aws_cdk as cdk

from raasta_infra.stack import RaastaStack

app = cdk.App()
RaastaStack(app, "Raasta", env=cdk.Environment(region=app.node.try_get_context("region") or "ap-south-1"))
app.synth()
