// The geofence handler closes an incident when Location Service confirms Papa is home.
@id("close-only-on-gps-home")
permit (
  principal == System::"geofence-handler",
  action == Action::"CloseIncident",
  resource is Incident
) when {
  context has proof_source && context.proof_source == "LOCATION_HOME_ENTER_CONFIRMED"
};
