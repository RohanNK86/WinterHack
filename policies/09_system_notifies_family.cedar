// Only the escalation workflow pages family, and only during an active incident.
@id("system-notifies-family")
permit (
  principal == System::"escalation",
  action == Action::"NotifyFamily",
  resource is Incident
) when {
  context.incident_status == "ACTIVE_OUTSIDE_HOME"
};
