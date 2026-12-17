// Real life: Papa is taken to hospital or a relative's house. A family admin may close
// with a written reason, but only after a responder is physically with him. Audited.
@id("admin-close-when-with-responder")
permit (
  principal is Responder,
  action == Action::"CloseIncidentWithReason",
  resource is Incident
) when {
  principal in Role::"FamilyAdmin" &&
  context.incident_status == "WITH_RESPONDER" &&
  context has reason_given && context.reason_given
};
