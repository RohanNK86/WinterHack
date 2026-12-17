// Raasta service worker: Web Push for Papa's wrist nudges and for family alerts.
// Payload (CONTRACT.md section 1): {"kind": "wrist_nudge" | "family_alert", "title", "body", "url"}.
// Chrome mirrors the notification to the paired watch, so the nudge buzzes on his wrist.

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

function safePath(url) {
  // Open only paths on our own origin.
  return typeof url === "string" && url.startsWith("/") && !url.startsWith("//") ? url : "/";
}

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { title: "Raasta", body: event.data ? event.data.text() : "" };
  }
  const wrist = data.kind === "wrist_nudge";
  const title = data.title || (wrist ? "Papa" : "Raasta");
  event.waitUntil(
    self.registration.showNotification(title, {
      body: data.body || "",
      icon: "/icons/icon-192.png",
      badge: "/icons/badge-96.png",
      lang: wrist ? "hi-IN" : "en-IN",
      tag: data.kind || "raasta",
      renotify: true,
      requireInteraction: !wrist, // a family alert stays until someone looks at it
      vibrate: wrist ? [400, 200, 400, 200, 400] : [200, 100, 200],
      data: { url: safePath(data.url) },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(safePath(event.notification.data && event.notification.data.url), self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      for (const c of list) {
        if (c.url === url && "focus" in c) return c.focus();
      }
      return self.clients.openWindow(url);
    }),
  );
});
