// Family can read the Memory Book they write.
@id("family-reads-memory")
permit (
  principal is Responder,
  action == Action::"ReadMemoryBook",
  resource is Elder
) when {
  principal in Role::"Family"
};
