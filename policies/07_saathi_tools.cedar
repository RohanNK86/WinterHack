// Saathi (the Strands agent) may read the Memory Book, give directions home and log questions.
@id("saathi-tools")
permit (
  principal == Agent::"saathi",
  action in [Action::"ReadMemoryBook", Action::"GetDirectionsHome", Action::"LogQuestion"],
  resource is Elder
);
