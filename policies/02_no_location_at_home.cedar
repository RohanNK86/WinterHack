// While Papa is home, nobody reads his live location. Not family, not the agent.
@id("no-location-at-home")
forbid (
  principal,
  action == Action::"ReadLiveLocation",
  resource is Elder
) when {
  context.inside_home
};
