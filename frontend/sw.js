// AGRI LINK SUDAN — Service Worker (Offline-first shell & API cache — Decisions 20, 21, 47)
const CACHE_NAME = "agri-link-sudan-v1";
const SHELL_ASSETS = [
  "/",
  "/static/styles.css",
  "/static/i18n.js",
  "/static/db.js",
  "/static/app.js",
  "/static/icons/icon.svg",
  "/manifest.webmanifest"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // Network-first for API GET requests with cache fallback
  if (url.pathname.startsWith("/api/v1/")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
          return res;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // Cache-first for app shell
  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req))
  );
});
