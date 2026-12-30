// Only cache the build's offline edition, never Yle headlines or external pages.
const base = self.registration.scope;
const prefix = "sisu-brief:" + base + ":";
const bucket = prefix + "v1";
const offline = new URL("offline.html", base).href;
const assets = [
  "icon-192.png",
  "icon-512.png",
  "icon-180.png",
  "manifest.webmanifest",
].map((path) => new URL(path, base).href);

async function saveEdition() {
  const response = await fetch(offline, { cache: "no-store" });
  if (
    !response.ok ||
    response.redirected ||
    !response.headers.get("Content-Type")?.includes("text/html")
  )
    throw Error("Invalid offline edition");
  const html = await response.clone().text();
  if (
    !html.includes('name="sisu-offline"') ||
    !html.trimEnd().endsWith("</html>")
  )
    throw Error("Incomplete offline edition");
  const cache = await caches.open(bucket);
  await cache.put(offline, response);
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      await (await caches.open(bucket)).addAll(assets);
      await saveEdition();
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (key.startsWith(prefix) && key !== bucket) await caches.delete(key);
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  url.search = "";
  url.hash = "";
  if (assets.includes(url.href)) {
    event.respondWith(
      caches
        .open(bucket)
        .then(async (cache) => (await cache.match(url.href)) || fetch(req)),
    );
    return;
  }
  if (
    req.mode !== "navigate" ||
    ![base, base + "index.html", offline].includes(url.href)
  )
    return;
  const live = fetch(req, { cache: "no-store" });
  event.waitUntil(live.then((r) => r.ok && saveEdition()).catch(() => {}));
  event.respondWith(
    (async () => {
      const response = await live.catch(() => null);
      if (response && response.status < 500) return response;
      return (
        (await (await caches.open(bucket)).match(offline)) ||
        response ||
        Response.error()
      );
    })(),
  );
});
