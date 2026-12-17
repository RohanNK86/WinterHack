"use client";

// Web Push: one service worker (/sw.js) for family alerts and Papa's wrist nudges.
// applicationServerKey = vapid_public from the raasta/runtime secret (NEXT_PUBLIC_VAPID_PUBLIC_KEY).

import { config } from "./config";

export function pushSupported() {
  return typeof window !== "undefined" && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
}

export async function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return null;
  return navigator.serviceWorker.register("/sw.js", { scope: "/" });
}

function urlBase64ToUint8Array(base64: string) {
  const padding = "=".repeat((4 - (base64.length % 4)) % 4);
  const raw = atob((base64 + padding).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

/** Ask permission and subscribe this browser. Returns the subscription JSON for /push/subscribe*. */
export async function subscribePush(): Promise<PushSubscriptionJSON> {
  if (!pushSupported()) throw new Error("This browser cannot receive notifications. On iPhone, add Raasta to the Home Screen first.");
  if (!config.vapidPublicKey && !config.useMocks) throw new Error("Notifications are not configured yet (no VAPID key).");
  const permission = await Notification.requestPermission();
  if (permission !== "granted") throw new Error("Notifications were not allowed. Allow them in the browser settings.");
  const reg = await registerServiceWorker();
  if (!reg) throw new Error("Could not start the notification service.");
  await navigator.serviceWorker.ready;
  if (!config.vapidPublicKey) {
    // Demo data: no push service to talk to. Show a local notification so the flow can be seen.
    await reg.showNotification("Raasta notifications on", { body: "Demo: real alerts arrive once the API is live.", icon: "/icons/icon-192.png" });
    return { endpoint: "https://fcm.googleapis.com/fcm/send/demo", keys: { p256dh: "demo", auth: "demo" } };
  }
  const existing = await reg.pushManager.getSubscription();
  const sub =
    existing ??
    (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(config.vapidPublicKey) }));
  return sub.toJSON();
}
