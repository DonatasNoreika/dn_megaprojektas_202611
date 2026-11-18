"""PWA ir Android (Trusted Web Activity) palaikymas.

- /manifest.webmanifest – programos aprašas (pavadinimas, ikonos, spalvos)
- /sw.js                – service worker (veikia visam saitui, todėl šaknyje)
- /offline/             – puslapis, rodomas nesant interneto
- /.well-known/assetlinks.json – patvirtina, kad Android programa priklauso
  šiam domenui; tada programoje nerodoma naršyklės adreso juosta.
"""
import json

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control

APP_NAME = "Megaprojektas"
THEME_COLOR = "#6366f1"
BACKGROUND_COLOR = "#ffffff"


def manifest(request):
    data = {
        "name": APP_NAME,
        "short_name": APP_NAME,
        "description": "Užduotys, daiktų inventorizacija ir muzikos grupių setlistai.",
        "lang": "lt",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "any",
        "background_color": BACKGROUND_COLOR,
        "theme_color": THEME_COLOR,
        "icons": [
            {"src": static("pwa/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("pwa/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("pwa/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return HttpResponse(
        json.dumps(data, ensure_ascii=False, indent=2),
        content_type="application/manifest+json; charset=utf-8",
    )


SERVICE_WORKER = """
// Megaprojekto service worker: puslapis be interneto + statinių failų talpykla.
const VERSION = "v1";
const STATIC_CACHE = "megaprojektas-static-" + VERSION;
const OFFLINE_URL = "/offline/";

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(STATIC_CACHE).then((c) => c.add(OFFLINE_URL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== STATIC_CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  // Puslapiai: visada iš serverio (duomenys turi būti švieži); be interneto – offline puslapis
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).catch(() => caches.match(OFFLINE_URL)));
    return;
  }

  // Statiniai failai (/static/): pirma talpykla, kitaip – tinklas
  const url = new URL(req.url);
  if (url.origin === location.origin && url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(STATIC_CACHE).then((c) => c.put(req, copy));
        }
        return res;
      }))
    );
  }
});
"""


@cache_control(no_cache=True)
def service_worker(request):
    response = HttpResponse(SERVICE_WORKER, content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    return response


def offline(request):
    return render(request, "core/offline.html")


def assetlinks(request):
    """Digital Asset Links Android programai (TWA)."""
    package = getattr(settings, "ANDROID_APP_PACKAGE", "")
    fingerprints = getattr(settings, "ANDROID_APP_SHA256_FINGERPRINTS", [])
    data = []
    if package and fingerprints:
        data.append(
            {
                "relation": ["delegate_permission/common.handle_all_urls"],
                "target": {
                    "namespace": "android_app",
                    "package_name": package,
                    "sha256_cert_fingerprints": fingerprints,
                },
            }
        )
    return JsonResponse(data, safe=False)
