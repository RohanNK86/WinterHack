// Every value is NEXT_PUBLIC_* (baked in at build time, visible to the browser). No secrets here.

const apiUrl = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

export const config = {
  apiUrl,
  /** In-browser fixtures from contracts/mocks. On when asked, or when there is no API to call. */
  useMocks: process.env.NEXT_PUBLIC_USE_MOCKS === "true" || apiUrl === "",
  region: process.env.NEXT_PUBLIC_AWS_REGION || "ap-south-1",
  userPoolId: process.env.NEXT_PUBLIC_COGNITO_USER_POOL_ID ?? "",
  userPoolClientId: process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID ?? "",
  mapsApiKey: process.env.NEXT_PUBLIC_MAPS_API_KEY ?? "",
  vapidPublicKey: process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY ?? "",
};

/** Real Cognito login only when talking to a real API and the pool is configured (gate G2). */
export const useCognito = !config.useMocks && config.userPoolId !== "" && config.userPoolClientId !== "";

/** The family's elder. The simulator always uses the shared demo elder. */
export const ELDER_ID = "papa";
export const DEMO_ELDER_ID = "papa-demo";
