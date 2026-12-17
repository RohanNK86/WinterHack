// The model chooses words; it never shares location, closes incidents or pages family.
@id("agent-never-shares-or-closes")
forbid (
  principal is Agent,
  action in [Action::"ReadLiveLocation", Action::"CloseIncident", Action::"CloseIncidentWithReason", Action::"NotifyFamily"],
  resource
);
