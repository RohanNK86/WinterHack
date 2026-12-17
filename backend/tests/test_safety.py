"""The safety rules judges will remember, as tests. If any of these fail, do not deploy.

1. Live GPS is blocked while Papa is home.
2. Only a Location Service home ENTER closes an incident. Words and taps never do.
3. Responders see location only once the ladder has reached them.
4. "I'm with Papa" needs the responder's phone within 50 m; it stops escalation, it does not close.
5. Admin close-with-reason only after a responder is with him.
6. The agent never shares location, closes incidents or pages family.
"""

import cedarpy
import pytest

from raasta.authz import (
    API_REQUEST,
    HOME_ENTER_CONFIRMED,
    Context,
    Principal,
    authorize,
    policy_text,
    schema_text,
)

PRIYA = Principal("Responder", "priya", ("Family", "FamilyAdmin"))
ROHIT = Principal("Responder", "rohit", ("Family",))
NEIGHBOUR = Principal("Responder", "sharma-ji", ("Neighbour",))
GEOFENCE = Principal("System", "geofence-handler")
ESCALATION = Principal("System", "escalation")
SAATHI = Principal("Agent", "saathi")

ACTIVE = {"incident_status": "ACTIVE_OUTSIDE_HOME", "inside_home": False}


def allowed(p, action, rtype, ctx, rid="papa"):
    return authorize(p, action, rtype, rid, ctx).allowed


def test_policies_validate_against_schema():
    result = cedarpy.validate_policies(policy_text(), schema_text())
    assert result.validation_passed, result.errors


def test_only_family_edits_the_memory_book():
    ctx = Context(inside_home=True)
    assert allowed(PRIYA, "EditMemoryBook", "Elder", ctx) and allowed(ROHIT, "EditMemoryBook", "Elder", ctx)
    assert not allowed(NEIGHBOUR, "EditMemoryBook", "Elder", ctx)
    assert not allowed(SAATHI, "EditMemoryBook", "Elder", ctx)


# --- 1. location privacy -------------------------------------------------------
def test_no_one_reads_location_while_home():
    ctx = Context(incident_status="NONE", inside_home=True, notified_responders=["priya"])
    assert not allowed(PRIYA, "ReadLiveLocation", "Elder", ctx)


def test_home_forbid_wins_even_if_an_incident_is_somehow_active():
    ctx = Context(incident_status="ACTIVE_OUTSIDE_HOME", inside_home=True, notified_responders=["priya"])
    assert not allowed(PRIYA, "ReadLiveLocation", "Elder", ctx)


def test_no_location_on_an_ordinary_walk():
    ctx = Context(incident_status="NONE", inside_home=False, notified_responders=[])
    assert not allowed(PRIYA, "ReadLiveLocation", "Elder", ctx)


# --- 3. notified responders only ---------------------------------------------
def test_notified_responder_reads_location_during_incident():
    ctx = Context(**ACTIVE, notified_responders=["priya"])
    assert allowed(PRIYA, "ReadLiveLocation", "Elder", ctx)


def test_not_yet_notified_neighbour_cannot_read_location():
    ctx = Context(**ACTIVE, notified_responders=["priya"])
    assert not allowed(NEIGHBOUR, "ReadLiveLocation", "Elder", ctx)


def test_daughter_keeps_the_map_after_ladder_moves_to_neighbour():
    ctx = Context(**ACTIVE, notified_responders=["priya", "sharma-ji"])
    assert allowed(PRIYA, "ReadLiveLocation", "Elder", ctx)
    assert allowed(NEIGHBOUR, "ReadLiveLocation", "Elder", ctx)


# --- 2. closure only by GPS -------------------------------------------------------
def test_geofence_handler_closes_on_confirmed_home_enter():
    ctx = Context(**ACTIVE, proof_source=HOME_ENTER_CONFIRMED)
    assert allowed(GEOFENCE, "CloseIncident", "Incident", ctx, rid="inc-1")


@pytest.mark.parametrize("proof", [None, API_REQUEST, "PAPA_SAID_IM_FINE", "BUTTON_TAP", "NEIGHBOUR_TEXT"])
def test_nothing_else_closes_an_incident(proof):
    ctx = Context(**ACTIVE, proof_source=proof)
    for who in (GEOFENCE, PRIYA, NEIGHBOUR, SAATHI):
        assert not allowed(who, "CloseIncident", "Incident", ctx, rid="inc-1"), (who, proof)


def test_a_human_cannot_close_even_with_the_magic_proof_string():
    """Only System::geofence-handler is permitted; a responder forging the string still fails."""
    ctx = Context(**ACTIVE, proof_source=HOME_ENTER_CONFIRMED)
    assert not allowed(PRIYA, "CloseIncident", "Incident", ctx, rid="inc-1")


# --- 4. with responder ----------------------------------------------------------
def test_with_responder_needs_colocation():
    near = Context(**ACTIVE, notified_responders=["rohit"], responder_distance_m=30)
    far = Context(**ACTIVE, notified_responders=["rohit"], responder_distance_m=900)
    assert allowed(ROHIT, "MarkWithResponder", "Incident", near, rid="inc-1")
    assert not allowed(ROHIT, "MarkWithResponder", "Incident", far, rid="inc-1")


def test_with_responder_needs_to_have_been_notified():
    ctx = Context(**ACTIVE, notified_responders=["priya"], responder_distance_m=10)
    assert not allowed(ROHIT, "MarkWithResponder", "Incident", ctx, rid="inc-1")


# --- 5. admin close with reason ---------------------------------------------------
def test_admin_close_needs_with_responder_state_and_a_reason():
    ok = Context(incident_status="WITH_RESPONDER", inside_home=False, reason_given=True)
    still_lost = Context(**ACTIVE, reason_given=True)
    no_reason = Context(incident_status="WITH_RESPONDER", inside_home=False, reason_given=False)
    assert allowed(PRIYA, "CloseIncidentWithReason", "Incident", ok, rid="inc-1")
    assert not allowed(PRIYA, "CloseIncidentWithReason", "Incident", still_lost, rid="inc-1")
    assert not allowed(PRIYA, "CloseIncidentWithReason", "Incident", no_reason, rid="inc-1")


def test_non_admin_family_cannot_close_with_reason():
    ok = Context(incident_status="WITH_RESPONDER", inside_home=False, reason_given=True)
    assert not allowed(ROHIT, "CloseIncidentWithReason", "Incident", ok, rid="inc-1")


# --- 6. the agent -----------------------------------------------------------------
@pytest.mark.parametrize("action", ["ReadMemoryBook", "GetDirectionsHome", "LogQuestion"])
def test_saathi_can_use_its_tools(action):
    assert allowed(SAATHI, action, "Elder", Context(**ACTIVE))


def test_saathi_never_reads_location_or_pages_family():
    ctx = Context(**ACTIVE, notified_responders=["priya"])
    assert not allowed(SAATHI, "ReadLiveLocation", "Elder", ctx)
    assert not allowed(SAATHI, "NotifyFamily", "Incident", ctx, rid="inc-1")


def test_only_escalation_workflow_pages_family_and_only_when_active():
    assert allowed(ESCALATION, "NotifyFamily", "Incident", Context(**ACTIVE), rid="inc-1")
    assert not allowed(ESCALATION, "NotifyFamily", "Incident", Context(incident_status="NONE"), rid="inc-1")
    assert not allowed(GEOFENCE, "NotifyFamily", "Incident", Context(**ACTIVE), rid="inc-1")


def test_geofence_can_notify_only_after_gps_confirmed_closure():
    ctx = Context(incident_status="CLOSED", inside_home=True, proof_source=HOME_ENTER_CONFIRMED)
    assert allowed(GEOFENCE, "NotifyFamily", "Incident", ctx, rid="inc-1")
    for who in (ESCALATION, SAATHI, PRIYA, NEIGHBOUR):
        assert not allowed(who, "NotifyFamily", "Incident", ctx, rid="inc-1")


@pytest.mark.parametrize("fields", [
    {"incident_status": "ACTIVE_OUTSIDE_HOME"},
    {"incident_status": "WITH_RESPONDER"},
    {"incident_status": "NONE"},
    {"inside_home": False},
    {"proof_source": None},
    {"proof_source": API_REQUEST},
])
def test_geofence_cannot_notify_without_gps_confirmed_closure(fields):
    ctx = Context(**{"incident_status": "CLOSED", "inside_home": True,
                     "proof_source": HOME_ENTER_CONFIRMED, **fields})
    assert not allowed(GEOFENCE, "NotifyFamily", "Incident", ctx, rid="inc-1")
