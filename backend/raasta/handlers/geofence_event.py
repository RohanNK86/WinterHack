"""EventBridge target for `Location Geofence Event` (owner: Rohan).

EXIT home       -> start walk, budget 100, inside_home=False
ENTER home      -> set home_enter_pending_at (debounce); the next ping >= 60 s later still inside
                   home confirms. Only then: Cedar CloseIncident as System::"geofence-handler" with
                   proof_source=LOCATION_HOME_ENTER_CONFIRMED, SendTaskSuccess {"outcome": "HOME"},
                   put Raasta.IncidentClosed.
ENTER/EXIT corridor -> inside_corridor flag.
This is the ONLY module allowed to use raasta.authz.HOME_ENTER_CONFIRMED (tests/test_safety_code.py greps for it).
"""


def handler(event, context):
    raise NotImplementedError("TODO(rohan)")
