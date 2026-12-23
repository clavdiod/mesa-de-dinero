// 23/12 (pedido de Clau): fuente y hora REAL de cada dato, no la hora en que la mesa miró. Solo muestra: no decide nada.
// Funciones puras (sin tocar la página) para poder probarlas: tests/test_sello_web.py
const SELLO_VIEJO_MIN = 30;   // con el mercado abierto, sin moverse más de esto = precio viejo
const _min = (h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5));
const _dm = (f) => `${f.slice(8, 10)}/${f.slice(5, 7)}`;

// q: precio de un papel {ultimo, fuente, operado: "2026-12-23T13:45"}; est: {fecha, hora} de la ronda. Devuelve {txt, viejo} o null
function selloPrecio(q, est) {
  if (!q || q.ultimo === null || q.ultimo === undefined || !q.fuente || !est || !est.fecha) return null;
  const op = String(q.operado || "");
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(op)) return { txt: `${q.fuente} · sin hora del último precio`, viejo: false };
  const dia = op.slice(0, 10), hora = op.slice(11, 16), ronda = _min(String(est.hora || "00:00"));
  if (dia > est.fecha) return { txt: `${q.fuente} · sin hora del último precio`, viejo: false };  // hora imposible: no se muestra
  if (dia < est.fecha) {
    // hasta las 11:30 es normal que todavía no haya operado
    return ronda < 11 * 60 + 30 ? { txt: `${q.fuente} · cierre del ${_dm(dia)}`, viejo: false }
      : { txt: `⏳ ${q.fuente} · sin operar desde el ${_dm(dia)}`, viejo: true };
  }
  if (_min(hora) >= 17 * 60) return { txt: `${q.fuente} · cierre de hoy`, viejo: false };
  // contra la hora de la ronda (hasta las 17): lo que pasó después la mesa todavía no lo miró
  if (Math.min(ronda, 17 * 60) - _min(hora) > SELLO_VIEJO_MIN) return { txt: `⏳ ${q.fuente} · sin operar desde las ${hora}`, viejo: true };
  return { txt: `${q.fuente} · operó ${hora}`, viejo: false };
}

// Dato con fecha (dólar oficial, riesgo país, reservas): "BCRA · 18/12"; si es de hoy y trae hora, "DolarApi · hoy 13:58"
function selloFecha(fuente, f, hoy) {
  const s = String(f || "");
  if (!/^\d{4}-\d\d-\d\d/.test(s)) return `${fuente} · sin fecha`;
  if (/T.*(Z|[+-]\d\d:?\d\d)$/.test(s)) {  // viene con huso horario: se pasa a hora argentina
    const d = new Date(s);
    if (isNaN(d)) return `${fuente} · sin fecha`;
    const o = { timeZone: "America/Argentina/Buenos_Aires" }, dia = d.toLocaleDateString("en-CA", o);
    return `${fuente} · ${dia === hoy ? `hoy ${d.toLocaleTimeString("en-GB", { ...o, hour: "2-digit", minute: "2-digit" })}` : _dm(dia)}`;
  }
  return `${fuente} · ${s.slice(0, 10) === hoy ? "hoy" : _dm(s)}`;
}

if (typeof module !== "undefined") module.exports = { selloPrecio, selloFecha };
