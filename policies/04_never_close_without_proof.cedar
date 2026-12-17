// "Haan, theek hoon", a button tap or a neighbour's text never closes an incident.
@id("never-close-without-proof")
forbid (
  principal,
  action == Action::"CloseIncident",
  resource is Incident
) unless {
  context has proof_source && context.proof_source == "LOCATION_HOME_ENTER_CONFIRMED"
};
