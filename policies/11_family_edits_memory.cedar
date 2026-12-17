// Only family decides what Saathi knows and which voice Papa hears. Saathi can never write its own facts.
@id("family-edits-memory")
permit (
  principal is Responder,
  action == Action::"EditMemoryBook",
  resource is Elder
) when {
  principal in Role::"Family"
};
