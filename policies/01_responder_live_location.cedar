// Responders see Papa's live location only during an incident outside home,
// and only once the escalation ladder has reached them.
@id("responder-live-location")
permit (
  principal is Responder,
  action == Action::"ReadLiveLocation",
  resource is Elder
) when {
  (context.incident_status == "ACTIVE_OUTSIDE_HOME" || context.incident_status == "WITH_RESPONDER") &&
  context.notified_responders.contains(principal)
};
