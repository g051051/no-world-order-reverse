import {MediaService} from "./media-service.js";

const prefix = new URL("media/", self.registration.scope).pathname;
const sessions = new Map();

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

async function pageFiles(id, clientID) {
  // When a tab is reloaded we forget its files; when the worker alone is
  // recycled, the still-open tab can re-supply the File objects.
  const source = await self.clients.get(clientID);
  const peers = source ? [source] : await self.clients.matchAll({type: "window"});
  if (!peers.length) throw Error("Choose the CD files again to continue.");
  return new Promise((resolve, reject) => {
    const channels = peers.map(() => new MessageChannel());
    const finish = () => { clearTimeout(timer); channels.forEach(c => c.port1.close()); };
    const timer = setTimeout(() => { finish(); reject(Error("Choose the CD files again to continue.")); }, 2000);
    peers.forEach((page, i) => {
      const {port1, port2} = channels[i];
      port1.onmessage = ({data}) => { if (data?.dll && data?.snd) { finish(); resolve(data); } };
      page.postMessage({type: "nwo-local-files", id}, [port2]);
    });
  });
}

async function serve(event, url) {
  if (!["GET", "HEAD"].includes(event.request.method)) return new Response(null, {status: 405});
  const route = url.pathname.slice(prefix.length);
  const slash = route.indexOf("/");
  if (slash < 0 || !/^[0-9a-f-]{36}$/.test(route.slice(0, slash))) return new Response(null, {status: 404});
  const id = route.slice(0, slash);
  const key = `${event.clientId}:${id}`;
  if (!sessions.has(key)) {
    if (sessions.size >= 8) sessions.delete(sessions.keys().next().value);
    sessions.set(key, pageFiles(id, event.clientId).then(files => MediaService.open(files)).catch(error => {
      sessions.delete(key);
      throw error;
    }));
  }
  try {
    const media = await sessions.get(key);
    return media.route(route.slice(slash), url.searchParams, event.request);
  } catch (error) {
    return new Response(error.message, {status: 422, headers: {"Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store"}});
  }
}

self.addEventListener("message", event => {
  if (event.source?.type === "window" && event.data?.type === "nwo-forget-files") {
    sessions.delete(`${event.source.id}:${event.data.id}`);
  }
});

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (url.origin === self.location.origin && url.pathname.startsWith(prefix)) {
    // Local media requests are fail-closed: never fall back to network.
    event.respondWith(serve(event, url));
  }
});
