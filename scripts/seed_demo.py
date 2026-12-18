"""Seed both elders from measured loops; repeat runs preserve live profiles and family edits.

Usage: python scripts/seed_demo.py --config <private.json> [--dry-run]
Config: {"elders": {"papa": {"loop": [[lon,lat],...], "phone_e164": "<Papa's phone>", "usual_walk_min":35},
                    "papa-demo": {"loop": [[lon,lat],...], "phone_e164": "<Papa's phone>"}},
         "responders": [{"user_id":"priya", "name":"Priya", "role":"daughter",
                         "phone_e164":"<from Subhash>", "cognito_sub":"<from Cognito>"}, ...]}
The first loop point is home. Keep this file outside the repository. No phone numbers are printed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import boto3
from botocore.exceptions import ClientError
from raasta import store
from shapely.geometry import LineString, Point
from shapely.geometry.polygon import orient


def polygons(loop):
    if len(loop) < 3 or any(
        len(p) != 2 or not -180 <= p[0] <= 180 or not -90 <= p[1] <= 90 for p in loop
    ):
        raise ValueError(
            "Each measured loop requires at least three valid [longitude, latitude] points"
        )
    lon0, lat0 = loop[0]
    sx, sy = 111320 * math.cos(math.radians(lat0)), 111320
    xy = [((lon - lon0) * sx, (lat - lat0) * sy) for lon, lat in loop]
    if xy[-1] != xy[0]:
        xy.append(xy[0])
    home = Point(0, 0).buffer(60, quad_segs=8)
    corridor = LineString(xy).buffer(40, quad_segs=4)

    def rings(poly):
        poly = orient(poly, sign=1)
        return [
            [[round(x / sx + lon0, 7), round(y / sy + lat0, 7)] for x, y in ring.coords]
            for ring in [poly.exterior, *poly.interiors]
        ]

    return {"home": rings(home), "corridor": rings(corridor)}


def validate(config):
    if set(config.get("elders", {})) != {"papa", "papa-demo"}:
        raise ValueError("Provide measured loops for both papa and papa-demo")
    for elder in config["elders"].values():
        polygons(elder["loop"])
        if not re.fullmatch(r"\+[1-9]\d{7,14}", elder.get("phone_e164", "")):
            raise ValueError("Every elder needs Papa's phone as phone_e164 (E.164)")
    responders = config.get("responders", [])
    if {r["user_id"] for r in responders} != {"priya", "sharma-ji", "guard-1"}:
        raise ValueError(
            "Provide priya, sharma-ji and guard-1 responder details from Subhash"
        )
    for r in responders:
        if not re.fullmatch(r"\+[1-9]\d{7,14}", r.get("phone_e164", "")) or not r.get(
            "cognito_sub"
        ):
            raise ValueError("Every responder needs a real E.164 phone and Cognito sub")
        if r["role"] not in {"daughter", "son", "neighbour", "guard"}:
            raise ValueError("Invalid responder role")


def put_if_missing(item):
    try:
        store.table().put_item(
            Item=store.dynamo(item), ConditionExpression="attribute_not_exists(PK)"
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def upsert(pk, sk, fields):
    fields = {k: v for k, v in store.dynamo(fields).items() if k not in ("PK", "SK")}
    names = {f"#f{i}": k for i, k in enumerate(fields)}
    values = {f":v{i}": v for i, v in enumerate(fields.values())}
    store.table().update_item(
        Key={"PK": pk, "SK": sk},
        UpdateExpression="SET " + ", ".join(f"#f{i} = :v{i}" for i in range(len(fields))),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def seed(config, dry_run=False):
    validate(config)
    if dry_run:
        return {"elders": 2, "geofences": 4, "responders": 6, "memory_facts": 6}
    location = boto3.client("location")
    collection = os.environ["GEOFENCE_COLLECTION"]
    facts = json.loads(
        (ROOT / "contracts/mocks/memory_list.json").read_text(encoding="utf-8")
    )["items"]
    for elder_id, elder in config["elders"].items():
        shapes = polygons(elder["loop"])
        for kind, polygon in shapes.items():
            location.put_geofence(
                CollectionName=collection,
                GeofenceId=f"{elder_id}-{kind}",
                Geometry={"Polygon": polygon},
            )
        home_lon, home_lat = elder["loop"][0]
        put_if_missing(
            {
                "PK": store.elder_pk(elder_id),
                "SK": "PROFILE",
                "display_name": "Papa",
                "home_geofence_id": f"{elder_id}-home",
                "corridor_geofence_id": f"{elder_id}-corridor",
                "home_lat": home_lat,
                "home_lon": home_lon,
                "phone_e164": elder["phone_e164"],
                "usual_walk_min": elder.get("usual_walk_min", 35),
                "inside_home": True,
                "inside_corridor": True,
                "risk_budget": 100,
                "nudge_sent": False,
                "ask_sent": False,
            }
        )
        # The phone number is deployment config, not a family edit: always apply it, even when
        # the profile already existed, so "ask Papa" calls have a number to dial.
        store.update_profile(elder_id, phone_e164=elder["phone_e164"])
        for order, responder in enumerate(config["responders"], 1):
            # Phone, name, role and Cognito sub are deployment config: apply them on every run, so the
            # people playing each role can change (e.g. a different Sharma-ji for the shoot). Other
            # attributes on the row are left alone.
            upsert(store.elder_pk(elder_id), f"RESP#{order:02}#{responder['user_id']}", responder)
        for fact in facts:
            put_if_missing(
                dict(PK=store.elder_pk(elder_id), SK=f"MEM#{fact['fact_id']}", **fact)
            )
    return {"elders": 2, "geofences": 4, "responders": 6, "memory_facts": 6}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    print(json.dumps(seed(config, args.dry_run)))


if __name__ == "__main__":
    main()
