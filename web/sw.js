// Service worker: recibe el aviso (sin contenido) y pide al Worker qué hay de nuevo.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  event.waitUntil((async () => {
    let titulo = "Mesa de dinero", cuerpo = "Hay novedades en la mesa.";
    let importante = false, tag = "mesa", silencioso = false, abrir = "";
    // 16/12: el push trae el texto de la ronda (cifrado). Antes se pedía al Worker y Cloudflare KV podía devolver la ronda
    // anterior: la compra de CLS de las 15:50 se mostró como "sin cambios", sin sonar. El pedido a /api/aviso sigue
    // igual porque es el acuse de recibo (si no llega, la mesa manda el aviso por ntfy).
    let enPush = null;
    try { enPush = event.data ? event.data.json() : null; } catch (_) { enPush = null; }
    const acuse = fetch("/api/aviso", { credentials: "include" }).then((r) => r.json()).catch(() => null);
    const a = (enPush && enPush.titulo) ? enPush : await acuse;
    if (a && a.titulo) { titulo = a.titulo; cuerpo = a.cuerpo; importante = !!a.importante; tag = a.tag || "mesa"; silencioso = !!a.silencioso; }
    if (/Revisión de la mañana/.test(titulo)) abrir = "revision";
    // 17/11: el parte "sin cambios" de cada ronda no suena ni vibra y reemplaza al anterior (no se apilan)
    await self.registration.showNotification(titulo, { body: cuerpo, icon: "icono-192.png", badge: "icono-192.png", tag,
      renotify: !silencioso, silent: silencioso, data: { abrir }, requireInteraction: importante, ...(silencioso ? {} : { vibrate: [200, 100, 200] }) });
    await acuse;  // que el acuse termine antes de que el navegador duerma al service worker
  })());
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  // 01/12: la revisión de la mañana se abre entera (avisos desplegados), no solo la app
  const abrir = (event.notification.data || {}).abrir || "";
  event.waitUntil(self.clients.matchAll({ type: "window" }).then((ws) => {
    if (ws[0]) { if (abrir) ws[0].postMessage({ abrir }); return ws[0].focus(); }
    return self.clients.openWindow(abrir ? `/#aviso=${abrir}` : "/");
  }));
});

// 19/11: si el navegador renueva o da de baja la suscripción, se pide una nueva y se registra sola (sin abrir la app)
// 01/12: Google la dio de baja (410) y no llegaron más avisos de la app hasta abrirla. Ahora el service worker también la
// revisa solo cada unas horas (periodicsync, si el celular lo permite) y la renueva si el servidor ya no la tiene.
async function renovarSuscripcion(forzar) {
  const post = async (ruta, cuerpo) => (await fetch(`/api/push/${ruta}`, { method: "POST", credentials: "include",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) })).json();
  const { clave } = await (await fetch("/api/push/clave", { credentials: "include" })).json();
  if (!clave) return;
  const pad = "=".repeat((4 - (clave.length % 4)) % 4), raw = atob((clave + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const nueva = () => self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, (c) => c.charCodeAt(0)) });
  let sub = await self.registration.pushManager.getSubscription();
  if (sub && !forzar) {
    const st = await post("estado", { endpoint: sub.endpoint });
    if (st.registrada && !st.vencida) return;
  }
  if (sub) { try { await sub.unsubscribe(); } catch (_) {} }
  sub = await nueva();
  await post("suscribir", sub.toJSON());
}
self.addEventListener("pushsubscriptionchange", (event) => {
  event.waitUntil(renovarSuscripcion(true).catch(() => { /* se reintenta al abrir la app */ }));
});
self.addEventListener("periodicsync", (event) => {
  if (event.tag === "revisar-avisos") event.waitUntil(renovarSuscripcion(false).catch(() => {}));
});
