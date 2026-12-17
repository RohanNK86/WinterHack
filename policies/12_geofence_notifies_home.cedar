// Closure reassurance is separate from escalation paging: only after GPS proves home.
@id("geofence-notifies-home")
permit (
  principal == System::"geofence-handler",
  action == Action::"NotifyFamily",
  resource is Incident
) when {
  context.incident_status == "CLOSED" &&
  context.inside_home &&
  context has proof_source && context.proof_source == "LOCATION_HOME_ENTER_CONFIRMED"
};
