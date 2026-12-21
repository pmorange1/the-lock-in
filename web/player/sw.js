"use strict";

const CACHE_NAME = "lockin-player-shell-v2";

const SHELL_FILES = [
  "/player/",
  "/player/manifest.webmanifest",
  "/player/css/player.css?v=2",
  "/player/app.js?v=65",
  "/player/images/brand/logo-seal.png",
  "/shared/css/tokens.css?v=3",
  "/shared/css/base.css?v=3",
  "/shared/css/components.css?v=3"
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.addAll(SHELL_FILES);
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (names) {
      return Promise.all(
        names
          .filter(function (name) {
            return name.startsWith("lockin-player-shell-") &&
                   name !== CACHE_NAME;
          })
          .map(function (name) {
            return caches.delete(name);
          })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (event) {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin
  ) {
    return;
  }

  if (url.pathname.startsWith("/api/")) {
    return;
  }

  const isShellFile = SHELL_FILES.some(function (file) {
    const shellUrl = new URL(file, self.location.origin);
    return shellUrl.pathname === url.pathname &&
           shellUrl.search === url.search;
  });

  if (!isShellFile) {
    return;
  }

  event.respondWith(
    caches.match(request).then(function (cached) {
      return cached || fetch(request);
    })
  );
});
