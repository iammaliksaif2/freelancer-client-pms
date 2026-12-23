// Freelancer PMS service worker: cache static assets + offline fallback.
// Dynamic pages (dashboard, projects, invoices) always go to the network
// first so data is never stale; only static files are cached.
const CACHE = "freelancer-pms-v1";
const STATIC_ASSETS = [
  "/offline",
  "/static/style.css",
  "/static/app.js",
  "/static/manifest.json",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;

  // Static assets: cache-first, then network (and refresh cache).
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(event.request).then((cached) =>
        cached || fetch(event.request).then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(event.request, copy));
          return res;
        })
      )
    );
    return;
  }

  // Pages: network-first, offline fallback when the server is unreachable.
  event.respondWith(
    fetch(event.request).catch(() =>
      caches.match("/offline").then((r) => r || new Response(
        "You are offline. Start the Freelancer PMS server and try again.",
        { headers: { "Content-Type": "text/plain" } }))
    )
  );
});
