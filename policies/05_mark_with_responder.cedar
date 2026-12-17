// A notified responder can say "I'm with Papa" only when their phone is within 50 m of him.
// This stops the escalation ladder but does NOT close the incident.
@id("mark-with-responder-only-when-colocated")
permit (
  principal is Responder,
  action == Action::"MarkWithResponder",
  resource is Incident
) when {
  context.incident_status == "ACTIVE_OUTSIDE_HOME" &&
  context.notified_responders.contains(principal) &&
  context has responder_distance_m && context.responder_distance_m <= 50
};
