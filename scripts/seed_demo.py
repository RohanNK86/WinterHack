"""Seed both elders from measured loops; repeat runs preserve live profiles and family edits.

Usage: python scripts/seed_demo.py --config <private.json> [--dry-run]
       python scripts/seed_demo.py --walks [--dry-run]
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
import random
import re
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import boto3
from botocore.exceptions import ClientError
from raasta import mocks, store
from raasta.memory import IST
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


def sample_walks(last_day):
    """Produce one fictional walk per day in a fixed progression ending on last_day."""
    rng = random.Random(2026)
    for age in range(27, -1, -1):
        day = last_day - timedelta(days=age)
        started = datetime.combine(day, time(17, 5), IST)
        sunset = datetime.combine(day, time(17, 17), IST)
        if age < 7:
            duration, stop_count = rng.choice((22, 23, 22)), rng.choice((3, 4))
        elif age < 14:
            duration, stop_count = rng.choice((19.5, 20, 20.5)), rng.choice((1, 2))
        else:
            duration, stop_count = rng.choice((17.5, 18, 18.5)), int(age % 5 == 0)
        stops = []
        for index in range(stop_count):
            stop_at = started + timedelta(minutes=(12 if age < 14 else 8) + index * 2.5)
            stops.append({
                "start_at": stop_at.isoformat(timespec="seconds"),
                "duration_s": rng.randrange(60, 101),
                "minutes_from_sunset": (stop_at - sunset).total_seconds() / 60,
                "lat": 13.032 if age < 7 else 13.033,
                "lon": 77.567,
            })
        distance = rng.randrange(1110, 1160)
        pattern = "lapping" if age == 2 else "pacing" if age == 9 else "direct"
        yield started.isoformat(timespec="seconds"), {
            "seeded": True,
            "duration_min": duration,
            "distance_m": distance,
            "speed_m_per_min": round(distance / duration, 2),
            "corridor_fraction": 1.0 if pattern == "direct" else 0.9,
            "is_usual_loop": True,
            "stops": stops,
            "max_distance_from_home_m": rng.randrange(350, 390),
            "path_pattern": pattern,
        }


def seed_walks(last_day, dry_run=False):
    rows = list(sample_walks(last_day))
    if dry_run:
        return {"walks_planned": len(rows) * 2}
    return {
        elder: sum(store.put_walk(elder, started, data) for started, data in rows)
        for elder in ("papa-demo", "papa")
    }


def _seed_walks_locally(last_day):
    """Exercise the same writes in memory when USE_MOCKS is enabled."""
    from moto import mock_aws

    store.table.cache_clear()
    try:
        with mock_aws():
            boto3.client("dynamodb", region_name="ap-south-1").create_table(
                TableName=os.environ.get("TABLE_NAME", "RaastaTable"), BillingMode="PAY_PER_REQUEST",
                KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
                AttributeDefinitions=[{"AttributeName": name, "AttributeType": "S"} for name in ("PK", "SK")],
            )
            result = seed_walks(last_day)
            return {"mode": "local mock", "written": result}
    finally:
        store.table.cache_clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--config", type=Path)
    mode.add_argument("--walks", action="store_true", help="seed only the 28-day synthetic walk history")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.walks:
        now = datetime.now(IST)
        last_day = now.date() - timedelta(days=now.time() < time(17, 30))
        if mocks.use_mocks() and not args.dry_run:
            os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
            result = _seed_walks_locally(last_day)
        else:
            result = seed_walks(last_day, args.dry_run)
        print(json.dumps(result))
        return
    config = json.loads(args.config.read_text(encoding="utf-8"))
    print(json.dumps(seed(config, args.dry_run)))


if __name__ == "__main__":
    main()
