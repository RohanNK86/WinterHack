// Login. Real Cognito (aws-amplify Auth) once G2 gives us a user pool; a demo login before that.
// Roles mirror Cognito groups (CONTRACT.md section 6). The UI uses them only to hide buttons;
// the API and Cedar decide every real permission.

import { config, useCognito } from "./config";

export type Group = "family" | "familyadmin" | "neighbour" | "guard";

export interface User {
  username: string;
  groups: Group[];
  /** "demo" = mock login, no token is sent. */
  source: "cognito" | "demo";
}

export const DEMO_USERS: { username: string; label: string; groups: Group[] }[] = [
  { username: "priya", label: "Priya (daughter, family admin)", groups: ["family", "familyadmin"] },
  { username: "rohit", label: "Rohit (son)", groups: ["family"] },
  { username: "sharma-ji", label: "Sharma-ji (neighbour)", groups: ["neighbour"] },
  { username: "guard-1", label: "Colony guard", groups: ["guard"] },
];

const USER_KEY = "raasta.user";
let configured = false;

async function amplifyAuth() {
  const [{ Amplify }, auth] = await Promise.all([import("aws-amplify"), import("aws-amplify/auth")]);
  if (!configured) {
    Amplify.configure({
      Auth: { Cognito: { userPoolId: config.userPoolId, userPoolClientId: config.userPoolClientId } },
    });
    configured = true;
  }
  return auth;
}

function save(user: User | null) {
  if (user) window.localStorage.setItem(USER_KEY, JSON.stringify(user));
  else window.localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new Event("raasta:auth"));
}

/** The signed-in user as last saved (synchronous, for rendering). */
export function currentUser(): User | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    if (!raw) return null;
    const user = JSON.parse(raw) as User;
    // A demo login never carries over to a build that talks to real Cognito, and vice versa.
    if (user.source !== (useCognito ? "cognito" : "demo")) return null;
    return user;
  } catch {
    return null;
  }
}

export function isAdmin(user: User | null) {
  return !!user?.groups.includes("familyadmin");
}

export function isFamily(user: User | null) {
  return !!user && (user.groups.includes("family") || user.groups.includes("familyadmin"));
}

function groupsFrom(payload: Record<string, unknown>): Group[] {
  const raw = payload["cognito:groups"];
  const list = Array.isArray(raw) ? raw : typeof raw === "string" ? raw.split(/[,\s]+/) : [];
  return list.filter((g): g is Group => ["family", "familyadmin", "neighbour", "guard"].includes(String(g)));
}

export type SignInResult = { ok: true; user: User } | { ok: false; newPasswordRequired?: boolean; reason: string };

export async function signIn(username: string, password: string): Promise<SignInResult> {
  if (!useCognito) {
    const demo = DEMO_USERS.find((u) => u.username === username);
    if (!demo) return { ok: false, reason: "Pick one of the demo people." };
    const user: User = { username: demo.username, groups: demo.groups, source: "demo" };
    save(user);
    return { ok: true, user };
  }
  const auth = await amplifyAuth();
  try {
    // A stale session blocks a new sign-in; start clean.
    await auth.signOut().catch(() => undefined);
    const res = await auth.signIn({ username, password });
    if (res.nextStep.signInStep === "CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED") {
      return { ok: false, newPasswordRequired: true, reason: "Choose a new password to finish signing in." };
    }
    if (!res.isSignedIn) return { ok: false, reason: `Sign-in needs another step (${res.nextStep.signInStep}).` };
    return { ok: true, user: await loadCognitoUser() };
  } catch (e) {
    return { ok: false, reason: e instanceof Error ? e.message : "Sign-in failed." };
  }
}

export async function confirmNewPassword(newPassword: string): Promise<SignInResult> {
  const auth = await amplifyAuth();
  try {
    const res = await auth.confirmSignIn({ challengeResponse: newPassword });
    if (!res.isSignedIn) return { ok: false, reason: `Sign-in needs another step (${res.nextStep.signInStep}).` };
    return { ok: true, user: await loadCognitoUser() };
  } catch (e) {
    return { ok: false, reason: e instanceof Error ? e.message : "Could not set the new password." };
  }
}

async function loadCognitoUser(): Promise<User> {
  const auth = await amplifyAuth();
  const session = await auth.fetchAuthSession();
  const payload = (session.tokens?.idToken?.payload ?? {}) as Record<string, unknown>;
  const user: User = {
    username: String(payload["cognito:username"] ?? payload["username"] ?? "family"),
    groups: groupsFrom(payload),
    source: "cognito",
  };
  save(user);
  return user;
}

/** The Cognito ID token for `Authorization: Bearer`. Amplify refreshes it when it expires. */
export async function idToken(): Promise<string | null> {
  if (!useCognito) return null;
  const auth = await amplifyAuth();
  try {
    const session = await auth.fetchAuthSession();
    const token = session.tokens?.idToken?.toString() ?? null;
    if (!token) save(null);
    return token;
  } catch {
    save(null);
    return null;
  }
}

export async function signOut() {
  if (useCognito) {
    const auth = await amplifyAuth();
    await auth.signOut().catch(() => undefined);
  }
  save(null);
}
