let FEEDBACK = [];
"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (x, d = 2) => (x === null || x === undefined || isNaN(x) ? "—" : Number(x).toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (x, d = 2) => (x === null || x === undefined ? "—" : `${x > 0 ? "+" : ""}${num(x, d)}%`);
const NOMBRES = { acciones: "Acciones", cedears: "CEDEARs", ons: "ONs", soberanos: "Soberanos", pesos_tasas: "Pesos y tasas",
  tecnico: "Técnico", fuerza_relativa: "Fuerza relativa", volumen_flujo: "Volumen y flujo", economista: "Economista", wallstreet: "Wall Street", cripto: "Cripto", adr: "Noche de Nueva York", panico: "Comprador de pánico", mundo: "Corresponsal (mundo)", ministro: "Ministro (política económica)", ganadores: "Cazador de ganadores", profesionales: "Herramientas de Wall Street", anticipo: "Anticipo (Nueva York)", anticipador: "Anticipador", macro_dolar: "Macro / dólar", noticias: "Noticias", historiador: "Historiador",
  hechos_emisor: "Hechos del emisor", calificadoras: "Calificadoras", riesgo: "Riesgo", jefe: "Comité", combinaciones: "Combinaciones (historia)", anticipador_arg: "Anticipador ARG", anticipador_mundo: "Anticipador Mundo" };

function toast(t) { const e = $("#toast"); e.textContent = t; e.classList.add("ver"); setTimeout(() => e.classList.remove("ver"), 2500); }
async function api(ruta, opt = {}) {
  const r = await fetch(`/api/${ruta}`, { headers: { "content-type": "application/json" }, ...opt });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.status);
  return r.json();
}
const put = (ruta, data) => api(ruta, { method: "PUT", body: JSON.stringify(data) });
const post = (ruta, data) => api(ruta, { method: "POST", body: JSON.stringify(data) });

// ---------- navegación ----------
function irA(v) {
  document.querySelectorAll(".tabs button, .vista").forEach((x) => x.classList.remove("activa"));
  document.querySelector(`.tabs button[data-v="${v}"]`)?.classList.add("activa");
  $(`#v-${v}`).classList.add("activa"); window.scrollTo(0, 0);
}
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => irA(b.dataset.v)));
$("#btn-ajustes").addEventListener("click", () => irA("ajustes"));
const fecha = (f) => (f ? `${f.slice(8, 10)}/${f.slice(5, 7)}` : "");
const fechaLarga = (f) => (f ? `${f.slice(8, 10)}/${f.slice(5, 7)}/${f.slice(2, 4)}` : "");
const MESES_TXT = ["ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic"];
function mercadoAbierto() {
  const ba = new Date(new Date().toLocaleString("en-US", { timeZone: "America/Argentina/Buenos_Aires" }));
  const m = ba.getHours() * 60 + ba.getMinutes(), d = ba.getDay();
  return d >= 1 && d <= 5 && m >= 630 && m <= 1020;
}

let ESTADO = {}, PROPS = [], USUARIO = { lista: [], cartera: [], ons: {}, capital: {}, decisiones: {}, operaciones: [] };

// ---------- propuestas ----------
const CONSEJO_TXT = { mantener: "Mantener", subir_stop: "Subir el stop", salir: "Salir", antes_balance: "Ojo, balance", cerca_stop: "Cerca del stop", cancelar: "Cancelar la orden", esperar: "Esperando precio" };
const CONSEJO_COL = { mantener: "verde", subir_stop: "verde", salir: "rojo", antes_balance: "amar", cerca_stop: "amar", cancelar: "rojo", esperar: "" };
function tarjeta(p) {
  const pl = p.plan, ok = esPendiente(p);
  const sen = (p.senales || []).filter((s) => s.texto).map((s) =>
    `<div class="agente"><b>${esc(NOMBRES[s.agente] || s.agente)}</b><span>${esc(s.texto)}</span></div>`).join("");
  const seg = p.seguimiento || {};
  const estadoSeg = seg.estado === "pendiente" ? "Esperando entrada" : seg.estado === "abierta" ? `Abierta · ${num(seg.r_actual, 2)}R`
    : seg.r !== undefined ? `Cerrada (${seg.estado}) · ${num(seg.r_neto, 2)}R neto` : seg.estado;
  // 03/12 (Clau): tarjeta corta (qué hacer, precios y una línea de por qué); lo largo, plegado en "Ver más"
  const resumen = String(p.resumen_jefe || ""), corto = resumen.length > 120 ? resumen.slice(0, 119).replace(/\s+\S*$/, "") + "…" : resumen;
  const vf = p.ficha_frio?.veredicto, colF = vf === "acompañan" ? "verde" : ["en contra", "cara"].includes(vf) ? "rojo" : "amar";
  return `<div class="card prop-corta" data-tarjeta="${esc(p.id)}">
    <div class="fila"><div><span class="tenue">${esc(fecha(p.fecha))} ${esc(p.hora)} · ${esc(p.sector || "")}</span>
      <div style="font-size:18px;font-weight:600">${esc(p.ticker)}${p.linea === "posicion" ? ` <span class="chip verde">📅 ${esc(p.meses)} meses</span>` : ""}</div>
      ${rankTxt(p) ? `<div class="tenue" style="font-size:13px">${rankTxt(p)}</div>` : ""}</div>
      <span class="chip ${p.decision === "aprobada" ? "verde" : p.decision === "rechazada" ? "rojo" : ""}">${esc(p.decision)}</span></div>
    ${seg.consejo ? `<div class="consejo ${CONSEJO_COL[seg.consejo.accion] || ""}"><b>${esc(CONSEJO_TXT[seg.consejo.accion] || seg.consejo.accion)}</b> ${esc(seg.consejo.texto)} <span class="tenue">(${esc(seg.consejo.hora || "")})</span></div>` : ""}
    <p style="margin:6px 0">${esc(corto)} <span class="chip ${p.confianza === "alta" ? "verde" : "amar"}">confianza ${esc(p.confianza)}</span>${vf ? ` <span class="chip ${colF}">🧊 en frío: ${esc(vf)}</span>` : ""}</p>
    <div class="grilla">
      <div class="met"><span>${p.precio_al_proponer && p.precio_al_proponer > pl.entrada * 1.005 ? `Compra solo si baja a (al proponer: ${num(p.precio_al_proponer)})` : "Compra límite"}</span><b>${num(pl.entrada)}</b></div>
      <div class="met"><span>Objetivo</span><b style="color:var(--verde)">${num(pl.objetivo)}</b></div>
      <div class="met"><span>Stop</span><b style="color:var(--rojo)">${num(pl.stop)}</b></div>
      <div class="met"><span>Tamaño · R neto</span><b>${num(pl.tamano_r, 1)}R · ${num(p.riesgo?.r_neto, 2)}</b></div>
    </div>
    <p class="tenue" style="margin:6px 0">${p.cantidad_sugerida ? `Cantidad sugerida: ${num(p.cantidad_sugerida, 0)} (≈ $${num(p.cantidad_sugerida * pl.entrada, 0)})${p.tamano_mitad ? ", la mitad de lo normal por la mala racha" : ""}. ` : ""}Arriesga ${num(pl.riesgo_pct, 1)}% para ganar ${num(pl.recompensa_pct, 1)}%. Vence ${esc(fecha(pl.vence))}.</p>
    ${p.tope_posicion ? `<p class="tenue" style="margin:6px 0">📏 ${esc(p.tope_posicion)}</p>` : ""}
    ${p.aviso_racha ? `<p style="margin:6px 0">⚠️ ${esc(p.aviso_racha)}</p>` : ""}
    ${p.liquidez?.texto ? `<p class="${p.liquidez.alerta ? "" : "tenue"}" style="margin:6px 0">${p.liquidez.fuerte ? "🚨" : p.liquidez.alerta ? "⚠️" : "💧"} ${esc(p.liquidez.texto)}</p>` : ""}
    ${p.costo_puntas?.texto ? `<p class="${p.costo_puntas.alerta ? "" : "tenue"}" style="margin:6px 0">${p.costo_puntas.alerta ? "⚠️" : "↔️"} ${esc(p.costo_puntas.texto)}</p>` : ""}
    ${p.arbitraje?.texto ? `<p class="tenue" style="margin:6px 0">💵 ${esc(p.arbitraje.texto)}</p>` : ""}
    ${p.exposicion?.texto ? `<p class="${p.exposicion.alerta ? "" : "tenue"}" style="margin:6px 0">${p.exposicion.alerta ? "⚠️ " : ""}🇦🇷 ${esc(p.exposicion.texto)}</p>` : ""}
    ${p.t_dabul?.texto ? `<p class="${p.t_dabul.entre > 1 && p.t_dabul.lugar === 1 ? "" : "tenue"}" style="margin:6px 0">🏅 ${esc(p.t_dabul.texto)}</p>` : ""}
    ${p.semaforo_arg?.texto ? `<p class="${p.semaforo_arg.color === "rojo" ? "" : "tenue"}" style="margin:6px 0">${{ verde: "🟢", amarillo: "🟡", rojo: "🔴" }[p.semaforo_arg.color] || "⚪"} ${esc(p.semaforo_arg.texto)}</p>` : ""}
    ${p.despegue?.texto ? `<p style="margin:6px 0">⏳ ${esc(p.despegue.texto)}</p>` : ""}
    ${p.equivocada?.texto ? `<p class="tenue" style="margin:6px 0">🔎 ${esc(p.equivocada.texto)}</p>` : ""}
    ${ok ? `<div class="grilla" style="grid-template-columns:1fr 1fr"><button data-dec="rechazada" data-id="${esc(p.id)}">Rechazar</button>
      <button class="prim" data-dec="aprobada" data-id="${esc(p.id)}">Aprobar</button></div>
      <p class="tenue" style="margin:4px 0">Aprobar solo la anota: la orden la cargás vos en tu broker.</p>` : ""}
    <details class="ver-mas"><summary>Ver más: por qué, libros, en frío y debate</summary>
      ${corto !== resumen ? `<p>${esc(resumen)}</p>` : ""}
      ${(p.libros || []).length ? `<div class="ficha-frio duda"><b>📚 Lo que dicen los libros:</b> ${p.libros.map(esc).join(" · ")}</div>` : ""}
      ${p.ficha_txt ? `<div class="ficha-frio ${colF === "verde" ? "ok" : colF === "rojo" ? "mal" : "duda"}"><b>🧊 En frío, antes de comprar:</b> ${esc(p.ficha_txt)}</div>` : ""}
      <p class="tenue">${p.principal ? `Plazo ${p.ruedas >= 40 ? "~" + Math.round(p.ruedas / 20) + " meses" : p.ruedas + " ruedas"} (idea de ${esc(nombreAg(p.principal))}). ` : ""}${esc((p.riesgo?.avisos || []).join(" "))}</p>
      ${p.debate ? `<div class="debate"><b>Alcista:</b> ${esc(p.debate.alcista)}</div><div class="debate baj"><b>Bajista:</b> ${esc(p.debate.bajista)}</div>` : ""}
      <details><summary>Lo que dijo cada agente</summary>${sen || '<p class="tenue">Sin detalle.</p>'}</details>
      <button class="chico" data-abrir-debate="${esc(p.ticker)}">Ver debate completo</button>
      <p class="tenue">Seguimiento en prueba: ${esc(estadoSeg)}</p>
    </details>
  </div>`;
}

// 30/11 (Clau): lo que no se decidió en su día vence solo (no ejecuta nada, deja de pedir decisión)
const esPendiente = (p) => p.decision === "pendiente" && p.fecha === HOY();
let ORDEN = new Map();
const rankTxt = (p) => { const r = p.ranking || {}, o = ORDEN.get(p.id);
  return (o ? `<b>${o}º</b> ` : "") + (r.ganancia_mes_pct != null ? `~${num(r.ganancia_mes_pct, 1)}% por mes esperado` : "") +
    (r.llega_5_1m_pct ? ` · llegó a +5% en un mes ${r.llega_5_1m_pct} de cada 100 veces` : ""); };
function pintarPropuestas() {
  const hoy = ESTADO.estado?.fecha;
  // 20/11 (Clau): primero la que más se espera ganar por mes; numeradas 1º, 2º, 3º
  const gm = (p) => p.ranking?.ganancia_mes_pct ?? -99;
  const activas = PROPS.filter((p) => p.fecha === hoy || p.seguimiento?.estado === "pendiente" || p.seguimiento?.estado === "abierta")
    .sort((a, b) => esPendiente(b) - esPendiente(a) || gm(b) - gm(a));
  ORDEN = new Map(activas.filter(esPendiente).map((p, i) => [p.id, i + 1]));
  // 03/12 (Clau): en "Para decidir" quedan solo las que esperan tu decisión; las ya decididas (compradas o
  // rechazadas) y las que sigue en prueba van abajo, plegadas
  const pend = activas.filter(esPendiente), resto = activas.filter((p) => !esPendiente(p));
  $("#lista-propuestas").innerHTML = (pend.length ? pend.map(tarjeta).join("") : '<div class="vacio">Nada para decidir ahora. Elegir no operar también es una decisión de la mesa.</div>')
    + (resto.length ? `<details class="card decididas"><summary><b>Ya decididas y en seguimiento</b> <span class="tenue">· ${resto.length}: ${resto.map((p) => esc(p.ticker)).join(", ")}</span></summary>${resto.map(tarjeta).join("")}</details>` : "");
  const cerradas = PROPS.filter((p) => !activas.includes(p)).slice(0, 40);
  $("#registro").innerHTML = cerradas.length ? `<div class="tabla-scroll"><table><tr><th>Fecha</th><th>Ticker</th><th>Decisión</th><th>Resultado</th><th class="n">R neto</th></tr>
    ${cerradas.map((p) => `<tr><td>${esc(fecha(p.fecha))}</td><td>${esc(p.ticker)}</td><td>${esc(p.decision)}</td><td>${esc(p.seguimiento?.estado)}</td><td class="n">${num(p.seguimiento?.r_neto, 2)}</td></tr>`).join("")}</table></div>`
    : '<p class="tenue">Todavía no hay operaciones cerradas.</p>';
  const e = ESTADO.estado?.esperanza || {};
  $("#esperanza").innerHTML = e.casos ? `<span class="chip">${e.casos} cerradas</span><span class="chip">${num(e.aciertos_pct, 0)}% aciertos</span>
    <span class="chip ${e.esperanza_r > 0 ? "verde" : "rojo"}">Esperanza ${num(e.esperanza_r, 2)}R por operación</span>` : "";
  document.querySelectorAll("[data-dec]").forEach((b) => b.addEventListener("click", async () => {
    try { await post("decision", { id: b.dataset.id, decision: b.dataset.dec }); VISTOS.add(b.dataset.id); guardarVistos(); toast("Anotado"); await cargar(); } catch (e) { toast(`No se pudo: ${e.message}`); }
  }));
}

// ---------- 🔔 avisos: la campanita del encabezado ----------
let AV_LEIDO = "";
// 01/12: venís de tocar la notificación de la revisión de la mañana (se abre cuando llegan los datos)
let ABRIR_REV = false, ABRIR_REV_PEND = /aviso=revision/.test(location.hash);
try { AV_LEIDO = localStorage.getItem("mesa_avisos_leido") || ""; } catch (_) {}
const avClave = (a) => `${a.fecha || ""} ${a.hora || ""}`;
function pintarAvisos() {
  const xs = (ESTADO.alertas || []).slice().sort((a, b) => avClave(b).localeCompare(avClave(a)));
  const nuevos = xs.filter((a) => avClave(a) > AV_LEIDO).length, g = $("#avisos-n");
  g.textContent = nuevos > 99 ? "99+" : nuevos; g.style.display = nuevos ? "" : "none";
  const porDia = new Map();
  xs.slice(0, 80).forEach((a) => { const d = a.fecha || ""; if (!porDia.has(d)) porDia.set(d, []); porDia.get(d).push(a); });
  const item = (a) => {
    const t = String(a.texto || ""), m = t.match(/^(\S+\s)?([A-Z][A-Z0-9.]{1,7}):\s*/);
    const tk = m ? m[2] : null, resto = m ? t.slice(m[0].length) : t;
    const corte = resto.search(/[;.](\s|$)/), corto = corte > 20 && corte < resto.length - 2 ? resto.slice(0, corte) : resto;
    const cab = `<span class="av-hora">${esc(a.hora || "")}</span>${m && m[1] ? esc(m[1]) : ""}${tk ? `<b class="link" data-abrir-debate="${esc(tk)}">${esc(tk)}</b>: ` : ""}${esc(corto)}`;
    const cls = `av-item${avClave(a) > AV_LEIDO ? " nuevo" : ""}`;
    const esVenta = /VEND|decidir/i.test(String(a.ticker || "")) && tk;
    const marcado = (FEEDBACK || []).some((f) => f.fecha === a.fecha && f.hora === a.hora && f.ticker === tk);
    const fb = esVenta ? (marcado ? ' <span class="chip">👎 marcado como error</span>'
      : ` <button class="chico" data-fb="${esc(JSON.stringify({ fecha: a.fecha, hora: a.hora, ticker: tk, texto: t.slice(0, 300) }))}">👎 estaba mal</button>`) : "";
    // 01/12: la revisión de la mañana se lee entera: un renglón por papel (y se abre sola si venís desde la notificación)
    if (Array.isArray(a.lineas) && a.lineas.length) {
      const id = `av-${(a.fecha || "").replace(/-/g, "")}-${(a.hora || "").replace(":", "")}`;
      return `<details class="${cls}" id="${id}" data-rev="1"${a.fecha === HOY() && ABRIR_REV ? " open" : ""}><summary><span class="av-hora">${esc(a.hora || "")}</span><b>${esc(a.ticker || "")}</b> · ${esc(String(a.texto || "").split(/(?<=\.)\s/)[0])} <span class="tenue">· ver todo</span></summary>`
        + `<ul class="rev-lineas">${a.lineas.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></details>`;
    }
    return corto === resto ? `<div class="${cls}">${cab}${fb}</div>`
      : `<details class="${cls}"><summary>${cab} <span class="tenue">· más</span>${fb}</summary><p class="tenue" style="margin:4px 0 0">${esc(resto.slice(corto.length).replace(/^[;.]\s*/, ""))}</p></details>`;
  };
  setTimeout(() => document.querySelectorAll("#lista-avisos [data-fb]").forEach((b) => b.onclick = async (ev) => {
    ev.preventDefault(); ev.stopPropagation();
    try { const f = JSON.parse(b.dataset.fb); FEEDBACK = [{ ...f, marcado: new Date().toISOString() }, ...(FEEDBACK || [])].slice(0, 300);
      await put("usuario/feedback_avisos", FEEDBACK); toast("Gracias: el auditor lo suma a sus casos"); pintarAvisos(); } catch (e) { toast("No se pudo guardar"); }
  }), 0);
  $("#lista-avisos").innerHTML = xs.length ? [...porDia].map(([d, l]) => `<div class="av-dia">${d === HOY() ? "Hoy" : esc(fecha(d))}</div>${l.map(item).join("")}`).join("")
    : '<p class="tenue">Sin avisos por ahora.</p>';
}
function abrirAvisos(abrir) {
  const p = $("#panel-avisos"), ab = abrir ?? p.style.display === "none";
  p.style.display = ab ? "" : "none";
  if (ab) {  // al abrir, se marcan como leídos (los nuevos quedan resaltados mientras está abierto)
    pintarAvisos();
    const ult = (ESTADO.alertas || []).map(avClave).sort().pop() || "";
    if (ult > AV_LEIDO) { AV_LEIDO = ult; try { localStorage.setItem("mesa_avisos_leido", ult); } catch (_) {} }
    $("#avisos-n").style.display = "none";
  }
}
$("#btn-avisos").addEventListener("click", (ev) => { ev.stopPropagation(); abrirAvisos(); });
// 01/12: tocar la notificación de la revisión de la mañana abre los avisos con la revisión desplegada
function abrirRevision() {
  // si la tarjeta de la revisión (con debate y balances) está en Hoy, se va ahí; si no, a la campanita
  const card = document.querySelector("#revision-manana");
  if (card && card.innerHTML.trim()) { card.scrollIntoView({ block: "start" }); try { history.replaceState(null, "", location.pathname + location.search); } catch (_) {} return; }
  ABRIR_REV = true; abrirAvisos(true);
  const d = document.querySelector("#lista-avisos details[data-rev][open]") || document.querySelector("#lista-avisos details[data-rev]");
  if (d) { d.open = true; d.scrollIntoView({ block: "start" }); }
  try { history.replaceState(null, "", location.pathname + location.search); } catch (_) {}
}
if ("serviceWorker" in navigator) navigator.serviceWorker.addEventListener("message", (ev) => { if (ev.data && ev.data.abrir === "revision") abrirRevision(); });
$("#cerrar-avisos").addEventListener("click", () => abrirAvisos(false));
document.addEventListener("click", (ev) => {
  const p = $("#panel-avisos");
  if (p.style.display !== "none" && !ev.target.closest("#panel-avisos")) abrirAvisos(false);
  if (ev.target.closest("#panel-avisos [data-abrir-debate]")) abrirAvisos(false);
});


// ---------- secciones plegables: títulos compactos con un resumen; se despliegan al tocarlos ----------
let PLEG_ABIERTOS = new Set();
try { PLEG_ABIERTOS = new Set(JSON.parse(localStorage.getItem("mesa_plegables") || "[]")); } catch (_) {}
const guardarPleg = () => { try { localStorage.setItem("mesa_plegables", JSON.stringify([...PLEG_ABIERTOS])); } catch (_) {} };
const RESUMEN_PLEG = {
  "comite": () => { const c = ESTADO.estado?.comite || {}, a = c.fecha === HOY() ? c.acta || [] : []; const ok = a.filter((x) => x.aprobada && x.propuesta);
    const n = a.length - ok.length;
    return ok.length ? "✅ para comprar: " + ok.map((x) => x.ticker).join(", ") + (n ? ` · ${n} descartadas` : "") : `ninguna para comprar hoy${n ? ` · ${n} descartadas` : ""}`; },
  "radar-ganadores": () => radarGanadores().slice(0, 3).map((x) => `${x.ticker} (${x.n})`).join(" · "),
  "cobros-hoy": () => { const c = (ESTADO.estado?.cobros || []).filter((x) => x.fecha >= HOY()).sort((a, b) => a.fecha.localeCompare(b.fecha))[0];
    return c ? `próximo ${diaTxt(c.fecha)} · ${c.ticker}${c.total != null ? " " + plataMon(c.total, c.moneda) : ""}` : ""; },
  "radar": () => { const r = radarDelDia(); const a = r.filter((x) => x.severidad === "alta");
    return `${r.length} movimiento${r.length === 1 ? "" : "s"} raro${r.length === 1 ? "" : "s"}${a.length ? ` · ${a.length} fuerte${a.length > 1 ? "s" : ""}: ${a.slice(0, 3).map((x) => x.ticker).join(", ")}` : ""}`; },
  "opciones-mesa": () => { const o = ESTADO.estado?.opciones || {}; const ap = (o.papeles || []).flatMap((p) => (p.ideas || []).filter((i) => i.aprobada).map((i) => p.ticker));
    return (ap.length ? "aprobadas: " + ap.join(", ") : "nada aprobado hoy") + ((o.papel || []).length ? ` · en papel $ ${num(o.resultado_papel, 0)}` : ""); },
  "renta-fija": () => { const r = ESTADO.estado?.renta_fija || {}; const l = [...(r.ons || []), ...(r.soberanos || [])];
    return l.length ? l.slice(0, 3).map((x) => `${x.ticker} ${num(x.tir, 1)}%`).join(" · ") + (l.length > 3 ? ` · +${l.length - 3}` : "") : ""; },
  "anticipos": () => { const e = ESTADO.estado || {}; const n = (e.anticipos || []).length, m = (e.anticipo_lista?.lista || []).length;
    const ex = Object.values(e.anticipo_listas || {}).filter((l) => l.activo).reduce((a, l) => a + (l.lista || []).length, 0);
    return [ex ? `${ex} a 2-4 semanas` : "ninguno a 2-4 semanas", m ? `${m} de corto plazo` : "", n ? `${n} en el día (NY)` : ""].filter(Boolean).join(" · "); },
};
function plegar(box) {
  if (box.dataset.plegando) return;
  box.dataset.plegando = "1";
  try {
    const id = box.id, h2 = box.firstElementChild;
    if (h2 && h2.tagName === "H2" && box.children.length > 1) {  // sección de Hoy: título + contenido
      const d = document.createElement("details"); d.className = "plegable";
      const sm = document.createElement("summary"); const ir = h2.dataset.ir;
      h2.querySelectorAll(".tenue").forEach((x) => { if (/ver /.test(x.textContent)) x.remove(); });
      h2.removeAttribute("data-ir"); h2.classList.remove("ir");
      const res = (RESUMEN_PLEG[id] || (() => ""))() || box.querySelectorAll(".evento, .agente, .rg-fila, details.grupo").length + " ítems";
      sm.append(h2); sm.insertAdjacentHTML("beforeend", `<span class="pleg-res">${esc(res)}</span>`);
      d.append(sm); const cu = document.createElement("div"); cu.className = "pleg-cuerpo";
      while (box.firstChild) cu.append(box.firstChild);
      if (ir) cu.insertAdjacentHTML("beforeend", `<p><button class="chico" data-ir="${esc(ir)}">Ver calendario ›</button></p>`);
      d.append(cu); box.append(d);
      d.open = PLEG_ABIERTOS.has(id);
      d.addEventListener("toggle", () => { d.open ? PLEG_ABIERTOS.add(id) : PLEG_ABIERTOS.delete(id); guardarPleg(); });
    } else if (h2 && h2.classList.contains("card") && h2.firstElementChild?.classList.contains("fila")) {  // tarjeta de Mercado
      const d = document.createElement("details"); d.className = h2.className + " plegable-card";
      const sm = document.createElement("summary"); sm.append(h2.firstElementChild);
      d.append(sm); while (h2.firstChild) d.append(h2.firstChild); h2.replaceWith(d);
      d.open = PLEG_ABIERTOS.has(id);
      d.addEventListener("toggle", () => { d.open ? PLEG_ABIERTOS.add(id) : PLEG_ABIERTOS.delete(id); guardarPleg(); });
    }
  } finally { delete box.dataset.plegando; }
}
const OBS_PLEG = new MutationObserver((ms) => { for (const m of ms) if (m.target.id && !m.target.dataset.plegando && !m.target.querySelector(":scope > details.plegable, :scope > details.plegable-card")) plegar(m.target); });
["radar-ganadores", "comite", "renta-fija", "opciones-mesa", "cobros-hoy", "licitaciones-hoy", "anticipos", "eventos-semana", "radar",
  "economista", "wallstreet", "ganadores", "profesionales", "adr", "ministro", "mae", "mundo", "cripto"].forEach((id) => {
  const b = document.getElementById(id); if (b) OBS_PLEG.observe(b, { childList: true });
});
// si un acceso directo apunta a algo plegado, se despliega
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-ir]"); if (!b) return;
  const sel = b.dataset.ir.split("|")[1], el = sel && $(sel);
  const d = el && (el.querySelector(":scope > details") || el.closest("details"));
  if (d && !d.open) d.open = true;
  for (let p = el && el.parentElement; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true;  // también "Más del mercado"
}, true);

function pintarEstado() {
  const est = ESTADO.estado || {}, ind = est.indicadores || {}, rp = est.riesgo_pais || {};
  $("#sub").textContent = est.fecha ? `${mercadoAbierto() ? "● Abierto" : "Cerrado"} · ronda ${fecha(est.fecha)} ${est.hora}` : "Todavía no corrió ninguna ronda";
  const clima = est.clima || "—";
  $("#clima").innerHTML = `<span class="chip ${clima === "malo" ? "rojo" : clima === "bueno" ? "verde" : "amar"}">Clima ${esc(clima)}</span>
    <span class="chip">Riesgo país ${num(rp.valor, 0)}${est.riesgo_pais_ayer ? ` (ayer ${num(est.riesgo_pais_ayer, 0)})` : ""}</span>`;
  pintarAvisos();
  if (ABRIR_REV_PEND && (ESTADO.alertas || []).length) { ABRIR_REV_PEND = false; setTimeout(abrirRevision, 0); }
  const d = est.dolares || {};
  // 23/12: cada número con su fuente y su fecha real (web/sello.js); si falta el dato, lo dice
  const iol = `IOL · ronda ${est.hora || "—"}`;
  const mets = [["MEP (AL30)", num(ind.mep_al30), "calculado con AL30"], ["CCL (AL30)", num(ind.ccl_al30), "calculado con AL30"], ["Canje MEP/CCL", pct(ind.canje_pct), "calculado con AL30"],
    ["GD30 vs AL30", pct(ind.spread_gd_al_30), iol], ["Brecha MEP", pct(ind.brecha_mep_pct), "MEP contra oficial"], ["Caución corta TNA", ind.caucion_tna == null ? "—" : num(ind.caucion_tna) + "%", iol],
    ["Oficial", num(d.oficial?.venta), selloFecha("DolarApi", d.oficial?.fecha, HOY())], ["Reservas BCRA (M US$)", num(est.reservas?.valor, 0), selloFecha("BCRA", est.reservas?.fecha, HOY())],
    ["Riesgo país", num(rp.valor, 0), selloFecha("ArgentinaDatos", rp.fecha, HOY())]];
  $("#indicadores").innerHTML = mets.map(([a, b, c]) => `<div class="met"><span>${a}</span><b>${b === "—" ? "sin dato" : b}</b>${b === "—" ? "" : `<small class="sello">${esc(c)}</small>`}</div>`).join("");
  // a qué hora son los datos del mercado
  if (est.fecha) {
    const hoyBA = HOY(), ahora = new Date(new Date().toLocaleString("en-US", { timeZone: "America/Argentina/Buenos_Aires" }));
    const [hh, mm] = String(est.hora || "0:0").split(":").map(Number);
    const min = est.fecha === hoyBA ? ahora.getHours() * 60 + ahora.getMinutes() - (hh * 60 + mm) : null;
    const hace = min === null ? "" : min < 1 ? " · recién" : min < 60 ? ` · hace ${min} min` : ` · hace ${Math.floor(min / 60)} h ${min % 60} min`;
    $("#hora-mercado").innerHTML = `Datos de la ronda de las <b>${esc(est.hora)}</b> ${est.fecha === hoyBA ? "de hoy" : `del ${esc(fecha(est.fecha))}`}${hace}`;
    $("#hora-mercado").classList.toggle("vieja", min === null || min > 20);
    document.querySelectorAll("[data-hora]").forEach((x) => (x.textContent = `· ${est.hora}`));
  }
  pintarEconomista();
  try { pintarDolarMep(); } catch (_) {}
  try { pintarRatios(); } catch (_) {}
  pintarWallStreet();
  pintarWsVivo();
  pintarAsimetria();
  pintarCurvas();
  pintarInforme();
  pintarManana();
  pintarMinistro();
  pintarGanadores();
  pintarProfesionales();
  pintarMundo();
  pintarCobros();
  pintarPronosticos();
  try { pintarComprasGrandes(); } catch (_) {}
  pintarCripto();
  pintarADR();
  pintarSenales();
  pintarInformes();
  pintarOportunidades();
  pintarResumenHoy();
  pintarRadarGanadores();
  pintarCarteraHoy();
  try { pintarParaVender(); } catch (_) {}
  pintarComite();
  try { pintarOficina(); } catch (_) {}
  $("#evaluados").innerHTML = (est.evaluados || []).map((e) => `<div class="card"><div class="fila"><b>${esc(e.ticker)}</b>
    <span class="chip ${e.riesgo.ok ? "verde" : "rojo"}">${e.riesgo.ok ? "Pasa" : "Rechazada"}</span></div>
    <p class="tenue">Entrada ${num(e.plan.entrada)} · stop ${num(e.plan.stop)} · objetivo ${num(e.plan.objetivo)} · ${num(e.riesgo.r_neto, 2)}R neto</p>
    ${e.riesgo.motivos.map((m) => `<p class="tenue">• ${esc(m)}</p>`).join("")}</div>`).join("") || '<p class="tenue">Nada pasó el filtro inicial en esta ronda.</p>';
  const c = ESTADO.consumo || { total: 0 }, tope = ESTADO.tope || 25000, u = (c.total / tope) * 100;
  $("#consumo").innerHTML = `<div class="card"><div class="fila"><b>${num(c.total, 0)} de ${num(tope, 0)}</b><span class="chip ${u >= 80 ? "rojo" : ""}">${num(u, 1)}%</span></div>
    <div class="barra-uso"><i style="width:${Math.min(100, u)}%"></i></div>
    <p class="tenue">Por tipo: ${Object.entries(c.por_tipo || {}).map(([k, v]) => `${esc(k)} ${v}`).join(" · ") || "—"}. Al 80% la mesa baja la frecuencia sola.</p></div>`;
}

let SIM_RES = null;
function licChip() {
  const hoy = HOY(), lim = new Date(Date.now() + 7 * 864e5).toLocaleDateString("en-CA", { timeZone: "America/Argentina/Buenos_Aires" });
  const xs = (ESTADO.estado?.eventos || []).filter((e) => e.tipo === "licitacion" && e.fecha >= hoy && e.fecha <= lim);
  if (!xs.length) return "";
  const hoyN = xs.filter((e) => e.fecha === hoy).length;
  return `<button class="chip ir verde" data-ir="propuestas|#licitaciones-hoy">🏦 ${hoyN ? `${hoyN} licitación${hoyN > 1 ? "es" : ""} hoy` : `${xs.length} licitaci${xs.length > 1 ? "ones" : "ón"} esta semana`} ›</button>`;
}
function cobChip() {
  const hoy = HOY(), lim = new Date(Date.now() + 7 * 864e5).toLocaleDateString("en-CA", { timeZone: "America/Argentina/Buenos_Aires" });
  const xs = (ESTADO.estado?.cobros || []).filter((c) => c.fecha >= hoy && c.fecha <= lim);
  return xs.length ? `<button class="chip ir verde" data-ir="propuestas|#cobros-hoy">💵 ${xs.length} cobro${xs.length > 1 ? "s" : ""} esta semana ›</button>` : "";
}
function pintarResumenHoy() {
  const est = ESTADO.estado || {}, rp = est.riesgo_pais || {}, ind = est.indicadores || {};
  const pend = PROPS.filter(esPendiente).length;
  const ops = Object.values(est.oportunidades || {}).reduce((n, l) => n + l.length, 0);
  const clima = est.clima || "—", t = SIM_RES?.total || {};
  const pr = est.fecha === HOY() ? est.protecciones || {} : {}, pens = Object.entries(pr.penitencia || {});
  const freno = pr.pausa || pr.mitad || pens.length ? `<div class="card" style="border-color:${pr.pausa ? "var(--rojo)" : "#d29922"}"><b>${pr.pausa ? "🛑 Protección activa: hoy el Comité no propone compras" : pr.mitad ? "⚠️ Mala racha: el Comité propone con la mitad del tamaño" : "⚠️ Papeles que vienen de perder"}</b>
    ${(pr.motivos || []).map((m) => `<p class="tenue" style="margin:4px 0 0">${esc(m)}</p>`).join("")}
    ${pens.length ? `<p class="tenue" style="margin:6px 0 0">${pens.map(([tk, x]) => `<b class="link" data-abrir-debate="${esc(tk)}">${esc(tk)}</b>`).join(" · ")} <span>(perdieron sus 2 últimas propuestas: es un aviso, se pueden proponer igual)</span></p>` : ""}</div>` : "";
  // 17/11: el parte de cada ronda (lo más nuevo arriba): la mesa dice qué decidió, incluido "no invertir"
  const partes = (est.partes || []).filter((x) => x && x.fecha === est.fecha);
  const colP = (x) => x.nivel === "atencion" ? "var(--rojo)" : x.nivel === "novedad" ? "#d29922" : "var(--verde)";
  // 18/12 (Clau: "hay avisos como el de 12.20 que no veo completos"): el parte viene corto; tocándolo se ve entero
  // (texto completo y todos los avisos de esa ronda). Partes viejos sin "detalle": se arma con los avisos de esa hora.
  const detalleP = (x) => {
    if (x.detalle) return x.detalle;
    const avs = (ESTADO.alertas || []).filter((a) => a.fecha === x.fecha && a.hora === x.hora && a.tipo !== "buen_dia" && a.texto);
    const t = avs.map((a) => `${a.ticker ? a.ticker + ": " : ""}${a.texto}`).join("\n\n");
    return t && (t.length > String(x.texto || "").replace(/….*$/, "").length + 5 || avs.length > 1) ? t : "";
  };
  const tituloP = (x) => String(x.titulo).replace(/^\S+\s+Ronda\s+\S+\s*/, "");
  const itemP = (x) => { const d = detalleP(x), cab = `<span class="av-hora">${esc(x.hora)}</span><b style="color:${colP(x)}">${esc(tituloP(x))}</b> `;
    return d ? `<details class="av-item av-parte"><summary>${cab}<span class="av-corto">${esc(x.texto)} <span class="link">Ver completo</span></span></summary><p class="av-completo">${esc(d)}</p></details>`
      : `<div class="av-item">${cab}${esc(x.texto)}</div>`; };
  const det0 = partes.length ? detalleP(partes[0]) : "";
  const partesHtml = partes.length ? `<details class="card partes-hoy${det0 ? " con-detalle" : ""}"><summary><b style="color:${colP(partes[0])}">${esc(partes[0].titulo)}</b>
      <span class="tenue">· ${partes.length} ronda${partes.length > 1 ? "s" : ""} hoy</span><p class="av-corto" style="margin:4px 0 0">${esc(partes[0].texto)}${det0 ? ` <span class="link">Ver completo</span>` : ""}</p></summary>
      ${det0 ? `<p class="av-completo" style="margin:4px 0 8px">${esc(det0)}</p>` : ""}
      ${partes.slice(1).map(itemP).join("")}</details>` : "";
  $("#resumen-hoy").innerHTML = freno + partesHtml + `<div class="card resumen">
    <div class="tiras" style="margin-top:0"><button class="chip ir ${clima === "malo" ? "rojo" : clima === "bueno" ? "verde" : "amar"}" data-ir="mercado|#economista">Clima ${esc(clima)} ›</button>
      <button class="chip ir" data-ir="mercado|#indicadores">Riesgo país ${num(rp.valor, 0)} ›</button><button class="chip ir" data-ir="mercado|#dolar-mep">MEP ${num(ind.mep_al30, 0)} ›</button>${licChip()}${cobChip()}</div>
    <div class="grilla" style="margin-top:10px">
      <button class="met ir" data-ir="propuestas|#titulo-decidir"><span>Para decidir ›</span><b>${pend}</b></button>
      <button class="met ir" data-ir="propuestas|#titulo-ops|ops"><span>Oportunidades ›</span><b>${ops}</b></button>
      <button class="met ir" data-ir="propuestas|#radar-ganadores"><span>🎯 Posibles ganadores ›</span><b>${radarGanadores().filter((x) => x.n >= 2).length || radarGanadores().length}</b></button>
      <button class="met ir" data-ir="ranking|#titulo-compras-grandes"><span>🔍 Compras grandes ›</span><b>${(est.compras_grandes || []).length}</b></button>
      <button class="met ir" data-ir="ranking|#simulacion"><span>Simulación (cerradas) ›</span><b style="color:var(--${(t.ganancia || 0) >= 0 ? "verde" : "rojo"})">${t.cerradas ? plata(t.ganancia) : "—"}</b></button>
      <button class="met ir" data-ir="ranking|#simulacion"><span>Abiertas en papel ›</span><b>${SIM_RES ? SIM_RES.abiertas || 0 : "—"}</b></button>
    </div></div>`;
}

// ---------- tus cobros (hoy, mañana, esta semana, el mes) ----------
const plataMon = (v, m) => (m === "USD" ? "US$ " : "$") + num(v);
function pintarCobros() {
  const cs = ESTADO.estado?.cobros || [], box = $("#cobros-hoy");
  if (!box) return;
  if (!cs.length) { box.innerHTML = USUARIO.cartera.length ? "" : ""; return; }
  const hoy = HOY(), d = (n) => new Date(Date.now() + n * 864e5).toLocaleDateString("en-CA", { timeZone: "America/Argentina/Buenos_Aires" });
  const finSem = (() => { const x = new Date(hoy + "T12:00:00"); x.setDate(x.getDate() + (7 - x.getDay()) % 7); return x.toISOString().slice(0, 10); })();
  const grupos = [["Hoy", (c) => c.fecha === hoy], ["Mañana", (c) => c.fecha === d(1)], ["Esta semana", (c) => c.fecha > d(1) && c.fecha <= finSem],
    ["Próximos 30 días", (c) => c.fecha > finSem && c.fecha <= d(30)]];
  const tot = (xs) => { const t = {}; for (const c of xs) if (c.total != null) t[c.moneda] = (t[c.moneda] || 0) + c.total;
    return Object.entries(t).map(([m, v]) => plataMon(v, m)).join(" + ") || "—"; };
  const fila = (c) => `<div class="evento"><span class="ev-ic">💵</span><span><b>${diaTxt(c.fecha)}</b> · <b class="link" data-abrir-debate="${esc(c.ticker)}">${esc(c.ticker)}</b>
    ${c.total != null ? `<b>${plataMon(c.total, c.moneda)}</b> <span class="tenue">(${c.renta ? "renta " + plataMon(c.renta, c.moneda) : ""}${c.renta && c.amortizacion ? " + " : ""}${c.amortizacion ? "amortización " + plataMon(c.amortizacion, c.moneda) : ""} · ${num(c.nominales, 0)} nominales)</span>`
      : `<span class="tenue">${esc(c.descripcion)}</span>`}</span></div>`;
  const bloques = grupos.map(([t, f]) => { const xs = cs.filter(f); return xs.length ? `<p style="margin:10px 0 4px"><b>${t}</b> · ${tot(xs)}</p>${xs.map(fila).join("")}` : ""; }).join("");
  if (!bloques) { box.innerHTML = ""; return; }
  box.innerHTML = `<h2 class="ir" data-ir="lista|#cal-vista">💵 Tus cobros <span class="tenue">· ver calendario ›</span></h2><div class="card">${bloques}
    <p class="tenue">Calculado con tus nominales de "Lo que tengo" y los flujos de cada papel (MAE / cargados). Te aviso al celular el día antes y el día del pago.</p></div>`;
}

let PLAZO = "corto";
// 18/12 (Clau: "dice oportunidad, pero no veo análisis de si está ok el precio o no vale la pena"):
// la conclusión arriba, y el análisis completo (ficha en frío, libros y cómo le fue a este tipo de entrada) en "Ver más".
// 18/12 (Clau, TECO2: "es poco claro, ¿se compra o no?"): arriba de todo, COMPRAR / ESPERAR / NO COMPRAR con el motivo.
function decisionOp(o) {
  const d = o.decision;
  if (!d) return "";
  const col = d.accion === "comprar" ? "verde" : d.accion === "no_comprar" ? "rojo" : "amar";
  return `<div style="border:2px solid var(--${col});border-radius:10px;padding:8px 10px;margin:8px 0">
    <b style="color:var(--${col});font-size:18px">${esc(d.titulo)}</b> <span>${esc(d.motivo)}</span>
    ${d.cuando ? `<div style="margin-top:4px"><b>Cuándo sí:</b> ${esc(d.cuando)}.</div>` : ""}</div>`;
}
function precioOp(o) {
  const p = o.precio;
  if (!p) return "";
  const col = p.vale === true ? "verde" : p.vale === false ? "rojo" : "amar";
  const s = SIM_RES?.por_setup?.[o.setup];
  const hist = s && s.cerradas ? `En papel, las entradas "${esc(o.setup)}" cerraron ${s.cerradas} veces: ganaron ${num(s.ganadoras_pct, 0)} de cada 100, promedio ${pct(s.promedio_pct, 1)}.` : "";
  return `<div class="vale-op" style="border-left:4px solid var(--${col});background:var(--${col}-bg);padding:8px 10px;border-radius:8px;margin:8px 0">
    <b style="color:var(--${col})">${esc(p.titulo)}</b>
    <details class="ver-mas"><summary class="link" style="font-size:14px;margin-top:4px">Ver análisis del precio</summary>
      <p style="margin:6px 0">${esc(p.texto)}</p>${hist ? `<p class="tenue">${hist}</p>` : ""}
      ${p.ficha ? `<p class="tenue">${esc(p.ficha)}</p>` : ""}
      ${(p.libros || []).map((l) => `<p class="tenue">${esc(l)}</p>`).join("")}</details></div>`;
}
function pintarOportunidades() {
  const ops = (ESTADO.estado?.oportunidades || {})[PLAZO] || [];
  const col = { verde: "verde", amarillo: "amar", rojo: "rojo" };
  $("#oportunidades").innerHTML = ops.length ? ops.map((o) => `<div class="card">
    <div class="fila"><div><b style="font-size:17px">${esc(o.ticker)}</b> <span class="tenue">${esc(o.setup)}</span></div>
    <span class="chip ${col[o.semaforo]}">${o.semaforo === "verde" ? "Pasa Riesgo" : o.semaforo === "amarillo" ? "Con cuidado" : "Riesgo la frena"}</span></div>
    ${decisionOp(o)}
    <p style="margin:6px 0">${esc(o.motivo)}</p>
    ${o.mesa ? `<p class="tenue">✔ La confirman: ${esc(o.mesa.a_favor.map(nombreAg).join(", "))}</p>` : ""}
    ${precioOp(o)}
    <div class="grilla"><div class="met"><span>Compra límite</span><b>${num(o.plan.entrada)}</b></div>
      <div class="met"><span>Objetivo</span><b style="color:var(--verde)">${num(o.plan.objetivo)} (${pct(o.plan.recompensa_pct, 1)})</b></div>
      <div class="met"><span>Stop</span><b style="color:var(--rojo)">${num(o.plan.stop)} (−${num(o.plan.riesgo_pct, 1)}%)</b></div>
      <div class="met"><span>Gana/arriesga neto</span><b>${num(o.r_neto, 2)}R</b></div></div>
    <p class="tenue">${esc(o.historia)}. Vence ${esc(o.plan.vence)}.</p>
    ${[...(o.riesgo.motivos || []), ...(o.riesgo.avisos || [])].map((m) => `<p class="tenue">• ${esc(m)}</p>`).join("")}
  </div>`).join("") : `<div class="vacio">Ninguna oportunidad confirmada por la mesa en este plazo.${ESTADO.estado?.oportunidades_observadas ? `<br>${ESTADO.estado.oportunidades_observadas} en observación: otros analistas no las confirman o la historia dice que esa idea no paga la comisión. Se miden en papel, no se muestran.` : ""}</div>`;
}
document.querySelectorAll("#ops-plazo button").forEach((b) => b.addEventListener("click", () => {
  PLAZO = b.dataset.plazo; document.querySelectorAll("#ops-plazo button").forEach((x) => x.classList.toggle("prim", x === b)); pintarOportunidades();
}));

function pintarInformes() {
  const inf = ESTADO.estado?.informes || {};
  const orden = ["acciones", "cedears", "bonos", "ons", "letras", "licitaciones", "pesos", "tecnico"];
  const html = orden.filter((k) => inf[k]).map((k, i) => { const x = inf[k];
    const lectura = x.lectura_ia || x.lectura_ia_previa;
    return `<details class="card" ${i === 0 ? "open" : ""}><summary><b>${esc(x.titulo)}</b></summary>
      ${lectura ? `<p>${esc(lectura)}${x.lectura_ia_hora ? ` <span class="tenue">(lectura de las ${esc(x.lectura_ia_hora)})</span>` : ""}</p>` : ""}<p class="tenue">${esc(x.resumen)}</p>
      <div class="tabla-scroll"><table><tr>${x.columnas.map((c, j) => `<th class="${j ? "n" : ""}">${esc(c)}</th>`).join("")}</tr>
      ${x.filas.map((f) => `<tr>${f.map((v, j) => `<td class="${j ? "n" : ""}">${esc(v)}</td>`).join("")}</tr>`).join("")}</table></div>
      ${x.nota ? `<p class="tenue">${esc(x.nota)}</p>` : ""}</details>`; }).join("");
  $("#informes").innerHTML = html || '<p class="tenue">Los informes aparecen después de la próxima ronda.</p>';
}

function pintarSenales() {
  const f = ($("#filtro-senales").value || "").toLowerCase();
  const ss = (ESTADO.estado?.senales || []).filter((s) => !f || s.ticker.toLowerCase().includes(f) || nombreAg(s.agente).toLowerCase().includes(f));
  const por = {};
  for (const x of ss) (por[x.agente] ||= []).push(x);
  $("#senales").innerHTML = ss.length ? Object.entries(por).map(([ag, xs]) => {
    const up = xs.filter((x) => x.direccion > 0).length, dn = xs.filter((x) => x.direccion < 0).length;
    return `<details class="grupo" ${f ? "open" : ""}><summary><b>${esc(nombreAg(ag))}</b>
      <span class="tenue">${xs.length} ${xs.length === 1 ? "señal" : "señales"}</span>
      ${up ? `<span class="chip verde">▲ ${up}</span>` : ""}${dn ? `<span class="chip rojo">▼ ${dn}</span>` : ""}</summary>
      ${xs.map((x) => `<div class="agente"><span class="chip ${x.direccion > 0 ? "verde" : x.direccion < 0 ? "rojo" : ""} link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</span><span>${esc(x.texto)}</span></div>`).join("")}</details>`;
  }).join("") : '<p class="tenue">Sin señales.</p>';
}
$("#filtro-senales").addEventListener("input", pintarSenales);

// documentos de A3/MAE: se abren a través de la mesa (el link directo de SharePoint falla en el celular)
async function abrirDoc(u, n) {
  toast("Bajando el documento…");
  try {
    const r = await fetch(docUrl(u, n), { credentials: "include" });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.status);
    const b = await r.blob(), url = URL.createObjectURL(b), a = document.createElement("a");
    a.href = url; a.download = (n || "documento").replace(/[^\w .\-áéíóúñÁÉÍÓÚÑ]/g, "").slice(0, 80) + ".pdf";
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
  } catch (e) { toast("No se pudo abrir: " + e.message); }
}
document.addEventListener("click", (ev) => { const b = ev.target.closest("[data-doc]"); if (b) { ev.preventDefault(); abrirDoc(b.dataset.doc, b.dataset.docN || ""); } });
const docUrl = (u, n = "") => (u && u.includes("mercadoabierto.sharepoint.com") ? `/api/doc?u=${encodeURIComponent(u)}&n=${encodeURIComponent(n)}` : u);

// ---------- favoritos (★): se agregan/quitan desde cualquier papel ----------
const esFav = (tk) => (USUARIO.lista || []).some((x) => x.ticker === String(tk).toUpperCase());
function estrella(tk, origen = "") {
  const on = esFav(tk);
  return `<button class="fav ${on ? "on" : ""}" data-fav="${esc(tk)}" data-fav-origen="${esc(origen)}" aria-label="${on ? "Quitar de" : "Agregar a"} favoritos ${esc(tk)}" title="${on ? "Quitar de favoritos" : "Agregar a favoritos"}">${on ? "★" : "☆"}</button>`;
}
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-fav]"); if (!b) return;
  ev.preventDefault(); ev.stopPropagation();
  const tk = b.dataset.fav.toUpperCase(), i = USUARIO.lista.findIndex((x) => x.ticker === tk);
  if (i >= 0) USUARIO.lista.splice(i, 1);
  else USUARIO.lista.push({ ticker: tk, precio: null, nota: b.dataset.favOrigen ? `Desde ${b.dataset.favOrigen} (${fecha(HOY())})` : "" });
  try { await put("usuario/lista", USUARIO.lista); } catch (x) { toast("No se pudo guardar: " + x.message); return; }
  document.querySelectorAll(`[data-fav="${CSS.escape(b.dataset.fav)}"]`).forEach((x) => { const on = i < 0; x.classList.toggle("on", on); x.textContent = on ? "★" : "☆"; });
  toast(i >= 0 ? `${tk} salió de favoritos` : `${tk} en favoritos: la mesa lo sigue desde la próxima ronda`);
  pintarUsuario(); pintarPronosticos();
}, true);

// ---------- reunión de la mesa (revisión semanal) ----------
function pintarReunion() {
  const r = ESTADO.estado?.reunion, box = $("#reunion");
  if (!box) return;
  if (!r) { box.innerHTML = ""; return; }
  const col = (v) => (v > 0 ? "verde" : v < 0 ? "rojo" : "texto");
  const ag = (r.agentes || []).filter((a) => a.casos >= 5).map((a) => `<tr><td>${esc(a.nombre)}</td><td class="n">${a.casos}</td><td class="n">${num(a.acierto_pct, 0)}%</td>
    <td class="n" style="color:var(--${col(a.promedio_pct)})">${pct(a.promedio_pct, 1)}</td><td class="n">${r.ajustes?.[a.agente] ? `×${num(r.ajustes[a.agente].factor, 2)}` : ""}</td></tr>`).join("");
  const pap = (r.papeles || []).slice(0, 10).map((p) => `<div class="evento"><span class="ev-ic">${p.acerto === true ? "✅" : p.acerto === false ? "❌" : "➖"}</span>
    <span><b class="link" data-abrir-debate="${esc(p.ticker)}">${esc(p.ticker)}</b> ${pct(p.ret, 1)} desde el ${esc(fecha(p.desde))}
    <span class="tenue">· la mesa ${p.mesa > 0 ? "lo veía a favor" : p.mesa < 0 ? "lo veía en contra" : "estaba dividida"}${p.favor.length ? ` · a favor: ${esc(p.favor.join(", "))}` : ""}${p.contra.length ? ` · en contra: ${esc(p.contra.join(", "))}` : ""}</span></span></div>`).join("");
  box.innerHTML = `<h2>🧑‍⚖️ Reunión de la mesa <span class="hora">· ${esc(fecha(r.fecha))}</span></h2><div class="card">
    <p class="tenue">Los analistas revisan todo lo que miraron desde el ${esc(fecha(r.desde))} (${r.senales} señales) contra lo que hizo el precio. Se repite cada día al cierre.</p>
    ${(r.lecciones || []).map((l) => `<p>• ${esc(l)}</p>`).join("")}
    ${ag ? `<div class="tabla-scroll"><table><tr><th>Analista</th><th class="n">Señales</th><th class="n">Acierto</th><th class="n">Prom.</th><th class="n">Ajuste</th></tr>${ag}</table></div>
      <p class="tenue">Ajuste = el voto de ese analista sube o baja por una semana según lo que pasó (máximo ±30%). Solo se ajusta a los de corto plazo: a los de meses no se los juzga en una semana.</p>` : ""}
    ${pap ? `<p style="margin-top:10px"><b>Los papeles que más se movieron</b></p>${pap}` : ""}
    ${(r.ciegos || []).length ? `<p class="tenue" style="margin-top:8px">Se nos escaparon: ${r.ciegos.map((c) => `${esc(c.ticker)} ${pct(c.ret, 0)}`).join(" · ")}</p>` : ""}</div>`;
}

// ---------- libreta de pronósticos ----------
const ESTADO_PRON = { se_dio: ["verde", "✅ Se dio"], fallo: ["rojo", "❌ Falló"], no_se_dio: ["", "➖ No se dio"], en_curso: ["amar", "⏳ En curso"], esperando: ["", "🕒 Espera apertura"] };
const ORIGEN_PRON = { anticipador_arg: "Anticipador ARG", anticipador_mundo: "Anticipador Mundo", ganadores: "Cazador", profesionales: "Wall Street", anticipador: "Anticipador", anticipo: "Anticipo NY", mundo: "Corresponsal", jefe: "Comité", oportunidad: "Oportunidad" };
let FILTRO_PRON = "fav";
function ultimoPronostico(tk) { return (ESTADO.estado?.pronosticos || []).find((x) => x.ticker === tk); }
function filaPron(x) {
  const [col, eti] = ESTADO_PRON[x.estado] || ["", x.estado];
  const dir = x.dir > 0 ? "sube" : "baja";
  return `<div class="item pron"><div class="item-cab">${estrella(x.ticker, ORIGEN_PRON[x.origen])}<b class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</b>
      <span class="tenue">${esc(ORIGEN_PRON[x.origen] || x.origen)} · ${esc(fecha(x.fecha))}</span><span class="chip ${col}">${eti}</span></div>
    <div class="item-det">Dijo: <b>${dir} ${num(x.objetivo_pct, 1)}%</b>${x.stop_pct ? ` (stop -${num(x.stop_pct, 1)}%)` : ""} hasta el ${esc(fecha(x.vence))}
      ${x.ref ? ` · desde ${num(x.ref)} → ahora ${num(x.ultimo ?? x.ref)} (<b style="color:var(--${x.ahora_pct > 0 ? "verde" : x.ahora_pct < 0 ? "rojo" : "texto"})">${pct(x.ahora_pct, 1)}</b> a favor) · mejor ${pct(x.mejor, 1)} · peor ${pct(x.peor, 1)}` : " · toma el precio en la primera ronda con BYMA abierto"}</div>
    ${x.texto ? `<div class="item-det tenue">${esc(x.texto)}</div>` : ""}
    ${(() => { const ops = (USUARIO.operaciones || []).filter((o) => o.ticker === x.ticker && o.fecha >= x.fecha && (!x.vence || (o.fecha_compra || o.fecha) <= x.vence));
      if (!ops.length) return ""; const g = ops.reduce((t, o) => t + (o.ganancia || 0), 0);
      return `<div class="item-det">👤 <b>Tu operación:</b> <span style="color:var(--${g >= 0 ? "verde" : "rojo"})"><b>${plata(g)}</b></span>
        ${x.estado === "se_dio" && g < 0 ? '<span class="tenue"> · el pronóstico se cumplió, pero se vendió después de que bajara: la lección es tomar ganancia cuando llega al objetivo</span>' : ""}</div>`; })()}</div>`;
}
let FILTRO_ORIG = null;
const DIAS_SEM = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
function tituloDia(f) { if (f === HOY()) return "Hoy"; const d = new Date(f + "T12:00:00"); return `${DIAS_SEM[d.getDay()][0].toUpperCase() + DIAS_SEM[d.getDay()].slice(1)} ${fecha(f)}`; }
const DIAS_PRON_ABIERTOS = new Set();
function pintarPronosticos() {
  const box = $("#pronosticos"); if (!box) return;
  const xs = ESTADO.estado?.pronosticos || [];
  if (!xs.length) { box.innerHTML = '<p class="tenue">Todavía no hay pronósticos anotados: la libreta arranca con la próxima ronda.</p>'; return; }
  const res = {};
  for (const x of xs) { const r = (res[x.origen] ||= { se_dio: 0, fallo: 0, no_se_dio: 0, abiertos: 0, suma: 0 });
    if (["se_dio", "fallo", "no_se_dio"].includes(x.estado)) { r[x.estado]++; r.suma += x.estado === "se_dio" ? x.objetivo_pct : x.estado === "fallo" ? -(x.stop_pct || 0) : x.ahora_pct || 0; } else r.abiertos++; }
  const tabla = `<div class="tabla-scroll"><table><tr><th>Quién</th><th class="n">Se dio</th><th class="n">No / falló</th><th class="n">Acierto</th><th class="n">Prom.</th><th class="n">Abiertos</th></tr>
    ${Object.entries(res).map(([o, r]) => { const c = r.se_dio + r.fallo + r.no_se_dio; return `<tr class="fila-ir ${FILTRO_ORIG === o ? "sel" : ""}" data-forig="${esc(o)}"><td><span class="link">${esc(ORIGEN_PRON[o] || o)}</span> ›</td><td class="n">${r.se_dio}</td><td class="n">${r.no_se_dio + r.fallo}</td>
      <td class="n">${c ? num(r.se_dio / c * 100, 0) + "%" : "—"}</td><td class="n">${c ? pct(r.suma / c, 1) : "—"}</td><td class="n">${r.abiertos}</td></tr>`; }).join("")}</table></div>`;
  const filtros = [["fav", "⭐ Favoritos"], ["abiertos", "⏳ En curso"], ["cerrados", "Cerrados"], ["todos", "Todos"]];
  const pasa = (x) => FILTRO_PRON === "fav" ? esFav(x.ticker) : FILTRO_PRON === "abiertos" ? ["en_curso", "esperando"].includes(x.estado)
    : FILTRO_PRON === "cerrados" ? ["se_dio", "fallo", "no_se_dio"].includes(x.estado) : true;
  const lista = xs.filter((x) => pasa(x) && (!FILTRO_ORIG || x.origen === FILTRO_ORIG))
    .sort((a, b) => String(b.fecha).localeCompare(String(a.fecha)) || (["en_curso", "esperando"].includes(b.estado) - ["en_curso", "esperando"].includes(a.estado))
      || String(b.hora || "").localeCompare(String(a.hora || "")));
  // agrupado por el día en que se sugirió, lo más nuevo arriba
  const porDia = []; for (const x of lista.slice(0, 80)) { const u = porDia[porDia.length - 1]; if (u && u[0] === x.fecha) u[1].push(x); else porDia.push([x.fecha, [x]]); }
  const listaHtml = porDia.map(([f, l]) => { const ok = l.filter((x) => x.estado === "se_dio").length, mal = l.filter((x) => ["fallo", "no_se_dio"].includes(x.estado)).length;
    const abierto = DIAS_PRON_ABIERTOS.has(f) || (!DIAS_PRON_ABIERTOS.size && f === porDia[0][0]);
    return `<details class="dia-pron" data-dia="${esc(f)}" ${abierto ? "open" : ""}><summary><b>${esc(tituloDia(f))}</b> <span class="tenue">· ${l.length} sugerido${l.length > 1 ? "s" : ""}${ok || mal ? ` · ✅ ${ok} · ❌ ${mal}` : ""}${l.some((x) => ["en_curso", "esperando"].includes(x.estado)) ? ` · ⏳ ${l.filter((x) => ["en_curso", "esperando"].includes(x.estado)).length}` : ""}</span></summary>${l.map(filaPron).join("")}</details>`; }).join("");
  box.innerHTML = `<div class="card">${tabla}<p class="tenue">Acierto = llegó al objetivo dentro del plazo. Prom. = resultado promedio a favor del pronóstico.</p></div>
    <div class="tiras" id="filtro-pron">${filtros.map(([k, t]) => `<button class="chico ${FILTRO_PRON === k ? "prim" : ""}" data-fpron="${k}">${t}</button>`).join("")}</div>
    ${FILTRO_ORIG ? `<p id="pron-orig" style="margin:8px 0"><span class="chip verde">Solo ${esc(ORIGEN_PRON[FILTRO_ORIG] || FILTRO_ORIG)} · ${lista.length}</span> <button class="chico" data-forig-x>✕ Ver todos</button></p>` : '<p class="tenue" style="margin:6px 0">Tocá un nombre de la tabla para ver solo sus pronósticos.</p>'}
    ${lista.length ? listaHtml : `<p class="tenue">${FILTRO_PRON === "fav" ? "Ninguno de tus favoritos tiene pronósticos todavía. Marcá ☆ en los papeles que te interesen." : "Nada para mostrar con este filtro."}</p>`}`;
  box.querySelectorAll("[data-fpron]").forEach((b) => b.onclick = () => { FILTRO_PRON = b.dataset.fpron; pintarPronosticos(); });
  box.querySelectorAll("details.dia-pron").forEach((d) => d.addEventListener("toggle", () => {
    if (!DIAS_PRON_ABIERTOS.size) box.querySelectorAll("details.dia-pron[open]").forEach((x) => DIAS_PRON_ABIERTOS.add(x.dataset.dia));
    d.open ? DIAS_PRON_ABIERTOS.add(d.dataset.dia) : DIAS_PRON_ABIERTOS.delete(d.dataset.dia); }));
  box.querySelectorAll("[data-forig]").forEach((tr) => tr.onclick = () => {
    FILTRO_ORIG = FILTRO_ORIG === tr.dataset.forig ? null : tr.dataset.forig; FILTRO_PRON = "todos"; pintarPronosticos();
    setTimeout(() => $("#filtro-pron")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50); });
  box.querySelector("[data-forig-x]")?.addEventListener("click", () => { FILTRO_ORIG = null; pintarPronosticos(); });
}

// ---------- alertas de nivel de cada favorito ----------
function alertasItem(x, i) {
  const disp = ESTADO.estado?.alertas_disparadas || {};
  const filas = (x.alertas || []).map((a, j) => { const d = disp[a.id], mon = a.moneda === "USD" ? "US$ " : "$";
    return `<div class="alerta-niv ${d ? "hecha" : ""}">🔔 ${a.tipo === "baja" ? "Si baja de" : "Si sube de"} <b>${mon}${num(a.nivel)}</b>${a.moneda === "USD" ? ' <span class="tenue">(en EE.UU.)</span>' : ""}
      ${d ? `<span class="chip verde">avisó el ${esc(fecha(d.fecha))} ${esc(d.hora)} a ${mon}${num(d.precio)}</span>` : '<span class="chip">activa</span>'}${a.nota ? ` <span class="tenue">${esc(a.nota)}</span>` : ""}
      <button class="quitar" data-quitar-alerta="${i},${j}" aria-label="Borrar alerta">✕</button></div>`; }).join("");
  return `<div class="item-det">${filas}
    <details class="nueva-alerta"><summary>＋ Avisarme si…</summary>
      <form class="fila-form" data-form-alerta="${i}"><select name="tipo"><option value="baja">baja de</option><option value="sube">sube de</option></select>
        <input name="nivel" placeholder="Precio" inputmode="decimal" required>
        <select name="moneda"><option value="ARS">$ (BYMA)</option><option value="USD">US$ (en EE.UU.)</option></select><button>Guardar</button></form>
    </details></div>`;
}



// ---------- 📌 tu cartera hoy: qué hacer con cada papel, en una línea ----------
function pintarCarteraHoy() {
  const box = $("#cartera-hoy"); if (!box) return;
  const sc = ESTADO.estado?.seguimiento_cartera || {};
  const xs = USUARIO.cartera.map((c) => sc[String(c.ticker).toUpperCase()]).filter(Boolean);
  if (!xs.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="card"><b>📌 Tu cartera hoy</b>${xs.map((g) => `<button class="cartel-fila ir" data-ir="lista|#cartera">
      <span class="tk">${esc(g.ticker)}</span><span class="cartel-dec mini ${g.color}">${esc(g.titular)}</span>
      <span class="tenue">${g.resultado_pct != null ? pct(g.resultado_pct, 1) : ""}</span></button>`).join("")}</div>`;
}

// ---------- 🚨 para vender (17/12, Clau): solo aparecen las que llegaron a su precio de salida Y la mesa lo confirmó
// (si al llegar la mesa dijo mantener, ahí no aparece). Las que esperan su precio van plegadas abajo.
function pintarParaVender() {
  const box = $("#para-vender"); if (!box) return;
  const sc = ESTADO.estado?.seguimiento_cartera || {};
  const hoyDe = (tk) => sc[tk]?.precio;
  const xs = USUARIO.cartera.map((c) => ({ ...c, tk: String(c.ticker).toUpperCase() }));
  const listas = xs.filter((c) => c.vender_avisado), espera = xs.filter((c) => c.vender_en && !c.vender_avisado);
  if (!listas.length && !espera.length) { box.innerHTML = ""; return; }
  const veN = { salir: "la mesa ve motivos para salir", atento: "la mesa ve más en contra que a favor" };
  const fila = (c) => { const m = c.vender_avisado, a = m.analisis || {};
    return `<div class="pv-fila"><span class="tk">${esc(c.tk)}</span>
      <span><b>VENDER</b> · ${m.precio || a.precio ? `llegó a $${num(a.precio || m.precio)}` : ""} ${esc(fecha(m.fecha))} ${esc(m.hora || "")}<br>
      <span class="tenue">${a.lado === "baja" ? `cayó al piso ($${num(m.baja)})` : `recuperó tu precio ($${num(m.sube)})`}${a.veredicto ? " · " + esc(veN[a.veredicto] || a.veredicto) : ""}</span></span>
      <span class="tenue">hoy $${num(hoyDe(c.tk))}</span></div>`; };
  const filaE = (c) => { const m = c.vender_en, a = m.analisis;
    return `<div class="pv-fila"><span class="tk">${esc(c.tk)}</span>
      <span>${m.sube ? `sube a $${num(m.sube)}` : ""}${m.sube && m.baja ? " · " : ""}${m.baja ? `baja a $${num(m.baja)}` : ""}
      ${a && a.veredicto === "mantener" ? `<br><span class="tenue">llegó el ${esc(fecha(a.fecha))} y la mesa dijo mantener</span>` : ""}</span>
      <span class="tenue">hoy $${num(hoyDe(c.tk))}</span></div>`; };
  box.innerHTML = `<div class="card${listas.length ? " pv-alerta" : ""}"><b>🚨 Para vender</b>
    ${listas.length ? listas.map(fila).join("") : '<p class="tenue" style="margin:6px 0">Ninguna por ahora: la mesa no confirmó ninguna venta.</p>'}
    ${listas.length ? '<p class="tenue" style="font-size:12px;margin:6px 0 0">Cuando la vendas, cargá la venta y sale de acá.</p>' : ""}
    ${espera.length ? `<details style="margin-top:6px"><summary class="tenue">Esperando su precio (${espera.length}): al llegar, analiza la mesa</summary>${espera.map(filaE).join("")}</details>` : ""}</div>`;
}

// ---------- seguimiento diario de lo que tenés: plazo, qué cambió hoy y decidir (la decisión es tuya) ----------
const NOM_ACC = { mantener: "Mantener", subir_stop: "Subir la alarma de venta", vender_mitad: "Vender la mitad", vender_todo: "Vender todo" };
const decidioHoy = (tk, acc) => { const d = USUARIO.decisiones?.[tk]; return d && d.fecha === HOY() && (!acc || d.sugerida === acc); };
function segCartera(tk) {
  const g = (ESTADO.estado?.seguimiento_cartera || {})[tk]; if (!g) return "";
  const pr = g.total ? Math.min(100, Math.round((g.dias || 0) / g.total * 100)) : 0;
  const d = USUARIO.decisiones?.[tk], hoyDec = d && d.fecha === HOY();
  const alts = ((USUARIO.cartera.find((y) => String(y.ticker).toUpperCase() === tk) || {}).alertas || []);
  const disp = ESTADO.estado?.alertas_disparadas || {};
  return `<div class="cartel-dec ${g.color || "verde"}">${esc(g.titular || NOM_ACC[g.sugerida])}</div>
    <div class="seg">
    ${g.total ? `<div class="fila"><b>Día ${g.dias} de ${g.total}</b><span class="tenue">hasta el ${esc(fecha(g.vence))}${g.plazo_cumplido ? " · <b>plazo cumplido</b>" : ""}</span></div>
      <div class="barra-plazo"><i style="width:${pr}%;${g.plazo_cumplido ? "background:var(--amar)" : ""}"></i></div><div class="tenue" style="font-size:12px">${esc(g.plazo_motivo || "")}</div>`
      : '<div class="tenue">Sin fecha de compra: cargala de nuevo con fecha para seguir el plazo.</div>'}
    ${(g.cambios_plazo || []).length ? `<div class="item-det">⏱️ <b>Plazo recalculado hoy:</b> ${g.cambios_plazo.map(esc).join(" ")}${g.vence_base && g.vence_base !== g.vence ? ` <span class="tenue">(el plazo original era hasta el ${esc(fecha(g.vence_base))})</span>` : ""}</div>` : ""}
    <div class="item-det"><b>Hoy:</b> ${g.cambios.map(esc).join(" ")}</div>
    <div class="item-det">Sugerido: <span class="chip ${g.sugerida === "vender_todo" ? "rojo" : g.sugerida === "mantener" ? "verde" : "amar"}"><b>${NOM_ACC[g.sugerida]}</b></span> ${esc(g.por_que || "")}</div>
    ${g.estructura ? `<div class="item-det tenue"><b>Gráfico:</b> ${esc(g.estructura)}</div>` : ""}
    ${(g.revision || []).length ? `<details class="item-det"><summary>🔎 Lo que miré antes de sugerir</summary>${g.revision.map(r => `<div>${esc(r)}</div>`).join("")}<div class="tenue">✔ = dice vender · ✖ = dice mantener</div></details>` : ""}
    ${hoyDec ? `<div class="item-det">✔ Hoy decidiste: <b>${esc(NOM_ACC[d.accion] || d.accion)}</b>${d.detalle ? ` (${esc(d.detalle)})` : ""}</div>` : ""}
    ${alts.length ? `<div class="item-det">${alts.map((a) => `🔔 ${a.tipo === "baja" ? "baja de" : "sube de"} <b>$${num(a.nivel)}</b> <span class="tenue">${esc(a.nota || "")}${disp[a.id] ? " · ya avisó" : ""}</span>`).join("<br>")}</div>` : ""}
    <button class="chico ${hoyDec ? "" : "prim"}" data-decidir="${esc(tk)}" style="margin-top:6px">${hoyDec ? "Cambiar decisión" : "Decidir"}</button></div>`;
}
function abrirDecidir(tk) {
  const g = (ESTADO.estado?.seguimiento_cartera || {})[tk]; if (!g) return;
  const caja = $("#decidir");
  caja.innerHTML = `<div class="fila"><b style="font-size:18px">${esc(tk)}</b><span class="tenue">${g.cantidad} · compra ${num(g.compra)} · ahora ${num(g.precio)} ${g.resultado_pct != null ? `(${pct(g.resultado_pct, 1)})` : ""}</span></div>
    ${g.total ? `<p class="tenue" style="margin:4px 0">Día ${g.dias} de ${g.total} (hasta el ${esc(fecha(g.vence))}).</p>` : ""}
    <p style="margin:6px 0"><b>Hoy:</b> ${g.cambios.map(esc).join(" ")}</p>
    ${g.compra_punta ? `<p class="tenue">⚠️ ${esc(g.compra_punta)}</p>` : ""}
    ${(ESTADO.estado?.graficos || {})[tk] ? `<p style="margin:6px 0"><button class="chico" id="ver-graf">📈 Ver gráfico (soportes, máximos, tu plan)</button></p><div id="graf-dec"></div>` : ""}
    ${g.por_que ? `<p style="margin:6px 0"><b>Por qué:</b> ${esc(g.por_que)}</p>` : ""}
    ${g.estructura ? `<p class="tenue"><b>Gráfico:</b> ${esc(g.estructura)}</p>` : ""}
    <div id="decidir-ops">${g.opciones.map((o, i) => `<button class="opcion ${o.sugerida ? "sug" : ""}" data-op="${i}"><b>${esc(NOM_ACC[o.accion])}</b>${o.sugerida ? ' <span class="chip verde">sugerido</span>' : ""}<small>${esc(o.texto)}</small></button>`).join("")}</div>
    <div id="decidir-form"></div>
    <p class="tenue" style="margin-bottom:0">La mesa no opera: lo hacés en tu broker y acá anotás lo que hiciste. <button class="chico" id="decidir-cerrar">Después</button></p>`;
  $("#decidir-fondo").style.display = "";
  $("#decidir-cerrar").onclick = cerrarDecidir;
  const bg = $("#ver-graf"); if (bg) bg.onclick = () => { bg.remove(); dibujarGrafico($("#graf-dec"), tk); };
  caja.querySelectorAll("[data-op]").forEach((b) => b.onclick = () => {
    // la que elegiste queda marcada (azul); el verde sigue siendo lo que sugiere la mesa
    caja.querySelectorAll("[data-op]").forEach((x) => { x.classList.remove("elegida"); x.querySelector(".chip-elegida")?.remove(); });
    b.classList.add("elegida"); b.querySelector("b").insertAdjacentHTML("afterend", ' <span class="chip chip-elegida">✔ elegiste</span>');
    formDecidir(tk, g, g.opciones[+b.dataset.op]);
  });
}
function cerrarDecidir() { $("#decidir-fondo").style.display = "none"; DECIDIR_POSPUESTOS.add(HOY()); }
const DECIDIR_POSPUESTOS = new Set();
function formDecidir(tk, g, o) {
  const f = $("#decidir-form");
  if (o.accion === "mantener") {
    f.innerHTML = `<div class="card"><p style="margin-top:0">Mantenés <b>${esc(tk)}</b>. ${esc(o.texto)}</p><button class="prim" id="ok-dec" style="width:100%">Mantener</button></div>`;
  } else if (o.accion === "subir_stop") {
    f.innerHTML = `<div class="card"><label>Nuevo stop <input id="dec-nivel" inputmode="decimal" value="${String(o.nivel).replace(".", ",")}"></label>
      <p class="tenue">En Cocos no hay orden stop: no cargás nada allá. Tocá el botón y la mesa vigila el precio cada 5 minutos; si llega a este nivel te manda 🚨 al celular y ahí vendés a mano.</p><button class="prim" id="ok-dec" style="width:100%">Guardar la alarma de venta</button></div>`;
  } else {
    f.innerHTML = `<div class="card"><label>Cantidad que vendiste <input id="dec-cant" inputmode="numeric" value="${o.cantidad}"></label>
      <label>Precio al que vendiste <input id="dec-precio" inputmode="decimal" value="${String(g.precio).replace(".", ",")}"></label>
      <p id="dec-resumen" style="font-weight:600"></p>
      <p class="tenue">Cargalo después de vender en tu broker (o con el precio de la orden que dejaste).</p><button class="prim" id="ok-dec" style="width:100%">Anotar la venta</button></div>`;
    // 05/11: la venta de ALUA quedó anotada con 1 en vez de 395: se muestra lo que se va a guardar antes de tocar el botón
    const pos0 = USUARIO.cartera.find((y) => String(y.ticker).toUpperCase() === tk);
    const resumen = () => {
      const n = Math.round(aNum($("#dec-cant").value)), pv = aNum($("#dec-precio").value), tot = pos0?.cantidad || 0;
      const r = pos0?.precio && n && pv ? Math.round((pv - pos0.precio) * Math.min(n, tot)) : null;
      $("#dec-resumen").textContent = n ? `Anotás ${num(Math.min(n, tot), 0)} de ${num(tot, 0)}${r === null ? "" : ` · resultado ${r < 0 ? "−" : "+"}$${num(Math.abs(r), 0)}`}` : "Poné la cantidad";
    };
    $("#dec-cant").oninput = resumen; $("#dec-precio").oninput = resumen; resumen();
  }
  f.scrollIntoView({ behavior: "smooth" });
  $("#ok-dec").onclick = async () => {
    try {
      let detalle = "";
      if (o.accion === "subir_stop") {
        const nivel = aNum($("#dec-nivel").value); if (!nivel) return toast("Poné el precio");
        const it = USUARIO.cartera.find((y) => String(y.ticker).toUpperCase() === tk); if (!it) return toast("No está en tu cartera");
        it.alertas = (it.alertas || []).filter((a) => !(a.tipo === "baja" && /stop/i.test(a.nota || "")));
        it.alertas.push({ id: `stop-${Date.now().toString(36)}`, tipo: "baja", nivel, moneda: "ARS", creada: HOY(), nota: `Stop (lo subiste el ${fecha(HOY())}): salir.`,
          dejar_correr: /dejar correr/i.test(o.texto || "") });  // 02/12: la del objetivo es del plan; la de asegurar ganancia, no
        await put("usuario/cartera", USUARIO.cartera); detalle = `stop en ${num(nivel)}`;
      } else if (o.accion !== "mantener") {
        const n = Math.round(aNum($("#dec-cant").value)), pv = aNum($("#dec-precio").value);
        const i = USUARIO.cartera.findIndex((y) => String(y.ticker).toUpperCase() === tk); if (i < 0 || !n || !pv) return toast("Revisá cantidad y precio");
        const pos = USUARIO.cartera[i], cant = Math.min(n, pos.cantidad);
        if (o.accion === "vender_todo" && cant !== pos.cantidad && !$("#ok-dec").dataset.confirmado) {
          $("#ok-dec").dataset.confirmado = "1"; $("#ok-dec").textContent = `Confirmar: vendiste ${cant} de ${pos.cantidad}`;
          return toast(`Elegiste vender todo (${pos.cantidad}) pero pusiste ${cant}. Si está bien, tocá de nuevo.`);
        }
        USUARIO.operaciones.unshift({ fecha: HOY(), ticker: tk, cantidad: cant, precio: pv, compra: pos.precio, fecha_compra: pos.fecha || null,
          resultado_pct: pos.precio ? Math.round((pv / pos.precio - 1) * 10000) / 100 : null, ganancia: pos.precio ? Math.round((pv - pos.precio) * cant) : null });
        pos.cantidad -= cant; if (pos.cantidad <= 0) USUARIO.cartera.splice(i, 1);
        await put("usuario/operaciones", USUARIO.operaciones.slice(0, 300)); await put("usuario/cartera", USUARIO.cartera);
        detalle = `vendiste ${cant} a ${num(pv)}`;
      }
      USUARIO.decisiones[tk] = { fecha: HOY(), accion: o.accion, sugerida: g.sugerida, detalle };
      await put("usuario/decisiones_cartera", USUARIO.decisiones);
      $("#decidir-fondo").style.display = "none"; pintarUsuario(); toast("Anotado: " + (NOM_ACC[o.accion] || o.accion) + (detalle ? ` (${detalle})` : ""));
      setTimeout(abrirDecisionPendiente, 400);
    } catch (x) { toast("No se pudo guardar: " + x.message); }
  };
}
// apenas entrás: si la mesa sugiere algo distinto de mantener y no decidiste hoy, aparece el cartel
function abrirDecisionPendiente() {
  if (DECIDIR_POSPUESTOS.has(HOY()) || $("#decidir-fondo").style.display !== "none") return;
  const g = Object.values(ESTADO.estado?.seguimiento_cartera || {}).find((x) => x.sugerida !== "mantener" && !decidioHoy(x.ticker, x.sugerida)
    && ESTADO.estado?.fecha === HOY());
  if (g) abrirDecidir(g.ticker);
}
document.addEventListener("click", (ev) => { const b = ev.target.closest("[data-decidir]"); if (b) abrirDecidir(b.dataset.decidir); });
$("#decidir-fondo").addEventListener("click", (ev) => { if (ev.target.id === "decidir-fondo") cerrarDecidir(); });

// ---------- Mi lista, cartera, capital ----------
const selloHtml = (q) => { const s = selloPrecio(q, ESTADO.estado); return s ? `<div class="sello${s.viejo ? " viejo" : ""}">${esc(s.txt)}</div>` : ""; };
function pintarUsuario() {
  const precios = ESTADO.estado?.precios || {};
  const color = (v) => (v > 0 ? "verde" : v < 0 ? "rojo" : "");
  $("#mi-lista").innerHTML = USUARIO.lista.length ? USUARIO.lista.map((x, i) => {
    const q = precios[x.ticker] || {}, dist = q.ultimo && x.precio ? (q.ultimo / x.precio - 1) * 100 : null;
    return `<div class="item"><div class="item-cab"><b class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</b>
        <span class="item-precio">${num(q.ultimo)} <span class="chip ${color(q.variacion)}">${pct(q.variacion)}</span></span>
        <button class="quitar" data-quitar-lista="${i}" aria-label="Quitar ${esc(x.ticker)}">✕</button></div>
      ${selloHtml(q)}
      ${(() => { const pr = ultimoPronostico(x.ticker); if (!pr) return ""; const [c, e] = ESTADO_PRON[pr.estado] || ["", pr.estado];
        return `<div class="item-det"><span class="chip ${c}">${e}</span> ${esc(ORIGEN_PRON[pr.origen] || pr.origen)} (${esc(fecha(pr.fecha))}): ${pr.dir > 0 ? "sube" : "baja"} ${num(pr.objetivo_pct, 1)}%${pr.ref ? ` · va ${pct(pr.ahora_pct, 1)}` : ""}</div>`; })()}
      ${alertasItem(x, i)}
      <div class="item-det">${x.precio ? `Tu precio ${num(x.precio)} · ${dist === null ? "sin cotización" : Math.abs(dist) < 0.3 ? "<b>¡en tu precio!</b>" : `está ${num(Math.abs(dist), 1)}% ${dist > 0 ? "arriba" : "abajo"}`}` : "Sin precio objetivo"}${x.nota ? ` · ${esc(x.nota)}` : ""}</div></div>`;
  }).join("") : '<p class="tenue">Agregá tickers para que la mesa los siga.</p>';
  $("#cartera").innerHTML = USUARIO.cartera.length ? USUARIO.cartera.map((x, i) => {
    const u = precios[x.ticker]?.ultimo, r = u && x.precio ? (u / x.precio - 1) * 100 : null;
    return `<div class="item"><div class="item-cab"><b class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</b>
        <span class="item-precio">${num(u)}${r === null ? "" : ` <span class="chip ${color(r)}">${pct(r)}</span>`}</span>
        <button class="quitar" data-quitar-cartera="${i}" aria-label="Quitar ${esc(x.ticker)}">✕</button></div>
      <div class="item-det">${num(x.cantidad, 0)} nominales · compra ${num(x.precio)}${u ? "" : " · sin cotización en la ronda"}</div>
      ${selloHtml(precios[x.ticker])}
      ${planCartera(x.ticker.toUpperCase())}
      ${segCartera(x.ticker.toUpperCase())}
      ${(() => { const p = (ESTADO.estado?.proyeccion_cartera || {})[x.ticker.toUpperCase()]; if (!p) return "";
        const col = /Vender/.test(p.consejo) ? "rojo" : /Tomar|Vigilar/.test(p.consejo) ? "amar" : "verde";
        const lin = [p.objetivo ? `🎯 Objetivo <b>${num(p.objetivo)}</b> (${pct(p.potencial_pct, 1)})` : "",
          p.piso ? `🛟 Piso <b>${num(p.piso)}</b> (${pct(p.a_piso_pct, 1)})` : ""].filter(Boolean).join(" · ");
        return `<div class="proy"><span class="chip ${col}"><b>${esc(p.consejo)}</b></span> <span>${esc(p.motivo || "")}</span>
          ${lin ? `<div class="item-det">${lin}${p.fuente_objetivo ? ` <span class="tenue">· objetivo: ${esc(p.fuente_objetivo)}</span>` : ""}</div>` : ""}
          ${p.rango_1m ? `<div class="item-det">📈 En 1 mes, lo normal (2 de cada 3 veces): entre <b>${num(p.rango_1m[0])}</b> y <b>${num(p.rango_1m[1])}</b></div>` : ""}
          ${p.proyeccion ? `<div class="item-det">💵 ${esc(p.proyeccion)}</div>` : ""}
          ${p.aviso_spread ? `<div class="item-det">⚠️ ${esc(p.aviso_spread)}</div>` : ""}</div>`; })()}
      ${(() => { const m = (ESTADO.estado?.ministro?.cartera || []).find((y) => y.ticker === x.ticker.toUpperCase());
        return m ? `<div class="item-det">🏛️ <b>Ministro:</b> ${esc(m.texto)}</div>` : ""; })()}
      ${(() => { const o = (ESTADO.estado?.opinion_cartera || {})[x.ticker.toUpperCase()]; if (!o) return "";
        return `<div class="item-det"><span class="chip ${o.veredicto === "a favor" ? "verde" : o.veredicto === "en contra" ? "rojo" : ""}">La mesa: ${esc(o.veredicto)}</span> ${o.favor} a favor · ${o.contra} en contra${o.balance ? ` · <b>balance el ${esc(fecha(o.balance))}</b>` : ""}</div>${o.principal ? `<div class="item-det">${esc(o.principal)}</div>` : ""}`; })()}</div>`;
  }).join("") : '<p class="tenue">Sin posiciones cargadas.</p>';
  const ops = USUARIO.operaciones || [];
  $("#operaciones").innerHTML = ops.length ? `<details class="dia-pron"><summary><b>📒 Ventas anotadas</b> <span class="tenue">· ${ops.length} · resultado ${plata(ops.reduce((a, o) => a + (o.ganancia || 0), 0))}</span></summary>
    ${ops.slice(0, 40).map((o) => `<div class="evento"><span class="ev-ic">${(o.ganancia || 0) >= 0 ? "✅" : "❌"}</span><span><b>${esc(fecha(o.fecha))}</b> · ${esc(o.ticker)} ${o.cantidad} a ${num(o.precio)}
      ${o.compra ? `<span class="tenue">(compra ${num(o.compra)}: ${pct(o.resultado_pct, 1)}, ${plata(o.ganancia)})</span>` : ""}</span></div>`).join("")}</details>` : "";
  const cap = USUARIO.capital || {};
  $("#capital-info").textContent = cap.monto_ars ? `1R = ${num(cap.monto_ars * (cap.riesgo_pct || 1) / 100, 0)} pesos de pérdida máxima por operación.` : "Si no lo cargás, se usa el de la configuración.";
  const tot = cap.total;
  $("#total-info").textContent = (tot?.monto ? `Cargaste ${tot.moneda === "USD" ? "US$" : "$"} ${num(tot.monto, 0)} el ${fecha(tot.fecha)}. ` : "") + "Sirve para ver cuánto llevás en el año y cuánto falta para tu tope (en la Revisión de la mañana). No cambia los montos de las propuestas. Volvé a cargarla solo si agregás o sacás plata.";
  document.querySelectorAll("[data-quitar-alerta]").forEach((b) => b.onclick = async () => {
    const [i, j] = b.dataset.quitarAlerta.split(",").map(Number); USUARIO.lista[i].alertas.splice(j, 1);
    await put("usuario/lista", USUARIO.lista); pintarUsuario(); toast("Alerta borrada"); });
  document.querySelectorAll("[data-form-alerta]").forEach((f) => f.onsubmit = async (ev) => {
    ev.preventDefault(); const i = +f.dataset.formAlerta, d = leerForm(f), nivel = aNum(d.nivel);
    if (!nivel) return toast("Poné el precio");
    (USUARIO.lista[i].alertas ||= []).push({ id: Date.now().toString(36), tipo: d.tipo, nivel, moneda: d.moneda, creada: HOY() });
    await put("usuario/lista", USUARIO.lista); pintarUsuario(); toast("Alerta guardada: la mesa la revisa en cada ronda y te avisa al celular"); });
  document.querySelectorAll("[data-quitar-lista]").forEach((b) => b.onclick = async () => { USUARIO.lista.splice(+b.dataset.quitarLista, 1); await put("usuario/lista", USUARIO.lista); pintarUsuario(); });
  document.querySelectorAll("[data-quitar-cartera]").forEach((b) => b.onclick = async () => { USUARIO.cartera.splice(+b.dataset.quitarCartera, 1); await put("usuario/cartera", USUARIO.cartera); pintarUsuario(); pintarCalendario(); });
  pintarCalendario();
}
const leerForm = (f) => Object.fromEntries(new FormData(f).entries());
const aNum = (s) => {
  if (s === "" || s === undefined || s === null) return null;
  const t = String(s).trim();
  // "1.234,56" (formato argentino) o "103.9" / "1234.5" (punto decimal)
  const v = t.includes(",") ? Number(t.replace(/\./g, "").replace(",", ".")) : Number(t);
  return isNaN(v) ? null : v;
};
$("#form-lista").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target); const t = d.ticker.trim().toUpperCase();
  if (USUARIO.lista.some((x) => x.ticker === t)) return toast("Ya está en la lista");
  USUARIO.lista.push({ ticker: t, precio: aNum(d.precio), nota: d.nota }); await put("usuario/lista", USUARIO.lista); ev.target.reset(); pintarUsuario(); toast("Agregado: entra en la próxima ronda");
});
$("#form-cartera").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target);
  USUARIO.cartera.push({ ticker: d.ticker.trim().toUpperCase(), cantidad: aNum(d.cantidad), precio: aNum(d.precio), fecha: HOY() });
  await put("usuario/cartera", USUARIO.cartera); ev.target.reset(); pintarUsuario(); toast("Cartera actualizada");
});
$("#form-capital").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target);
  USUARIO.capital = { ...(USUARIO.capital || {}), monto_ars: aNum(d.monto_ars), riesgo_pct: aNum(d.riesgo_pct) || 1 }; await put("usuario/capital", USUARIO.capital); pintarUsuario(); toast("Guardado");
});

$("#form-total").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target), monto = aNum(d.monto);
  if (!(monto > 0)) return toast("Poné tu plata total");
  USUARIO.capital = { ...(USUARIO.capital || {}), total: { monto, moneda: d.moneda === "USD" ? "USD" : "ARS", fecha: HOY() } };
  await put("usuario/capital", USUARIO.capital); ev.target.reset(); pintarUsuario(); toast("Guardado: lo ves en la próxima revisión de la mañana");
});

// ---------- ONs: calendario y simulador ----------
function flujo(on, nominales, desde) {
  return (on.flujos || []).filter((f) => f.fecha > desde).map((f) => {
    const i = nominales * f.interes / 100, a = nominales * f.amortizacion / 100; return { fecha: f.fecha, interes: i, amortizacion: a, total: i + a };
  });
}
function tir(precio100, fl, hoy) {
  if (!fl.length) return null;
  const pts = fl.map((f) => [(new Date(f.fecha) - new Date(hoy)) / 864e5 / 365, f.total]);
  const vpn = (r) => pts.reduce((s, [t, c]) => s + c / Math.pow(1 + r, t), 0) - precio100;
  let lo = -0.9, hi = 5; if (vpn(lo) * vpn(hi) > 0) return null;
  for (let k = 0; k < 200; k++) { const m = (lo + hi) / 2; if (vpn(lo) * vpn(m) <= 0) hi = m; else lo = m; }
  return ((lo + hi) / 2) * 100;
}
const HOY = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Argentina/Buenos_Aires" });

function pintarCalendario() {
  const filas = [];
  for (const pos of USUARIO.cartera) { const tk = pos.ticker.toUpperCase(), on = USUARIO.ons[tk] || ESTADO.estado?.flujos_bonos?.[tk]; if (!on) continue;
    for (const f of flujo(on, pos.cantidad, HOY())) filas.push({ ...f, ticker: pos.ticker, moneda: on.moneda }); }
  filas.sort((a, b) => a.fecha.localeCompare(b.fecha));
  // por mes, plegado: tocás el mes y ves cada cobro (pesos y dólares por separado, no se suman)
  const MESES_LARGO = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
  const esUsd = (f) => /USD|US\$|D[OÓ]LAR/i.test(f.moneda || "");
  const mon = (f, v) => (esUsd(f) ? "US$ " : "$") + num(v);
  const porMes = {}; for (const f of filas) (porMes[f.fecha.slice(0, 7)] ||= []).push(f);
  const tot = (xs) => { const a = xs.filter((f) => !esUsd(f)).reduce((t, f) => t + f.total, 0), u = xs.filter(esUsd).reduce((t, f) => t + f.total, 0);
    return [a ? "$" + num(a) : "", u ? "US$ " + num(u) : ""].filter(Boolean).join(" + "); };
  const dias = (f) => Math.round((new Date(f) - new Date(HOY())) / 864e5);
  const prox = filas[0];
  $("#calendario").innerHTML = filas.length ? `${prox ? `<p style="margin:6px 0">Próximo: <b>${esc(fecha(prox.fecha))}</b> · ${esc(prox.ticker)} <b>${mon(prox, prox.total)}</b> <span class="tenue">(faltan ${dias(prox.fecha)} días)</span></p>` : ""}
    ${Object.entries(porMes).slice(0, 12).map(([m, xs], k) => `<details class="dia-pron" ${k === 0 ? "open" : ""}><summary><b>${MESES_LARGO[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}</b>
      <span class="tenue">· ${tot(xs)} · ${xs.length} cobro${xs.length > 1 ? "s" : ""}</span></summary>
      ${xs.map((f) => `<div class="evento"><span class="ev-ic">💵</span><span><b>${esc(fecha(f.fecha))}</b> · <b class="link" data-abrir-debate="${esc(f.ticker)}">${esc(f.ticker)}</b> <b>${mon(f, f.total)}</b>
        <span class="tenue">${f.amortizacion ? `(renta ${num(f.interes)} + amortización ${num(f.amortizacion)})` : "(renta)"} · ${dias(f.fecha) >= 0 ? `faltan ${dias(f.fecha)} d` : "cobrado"}</span></span></div>`).join("")}</details>`).join("")}`
    : '<p class="tenue">Cargá en "Lo que tengo" tus bonos, ONs y letras con sus nominales: la mesa baja sola sus flujos de pago (MAE) y calcula cuánto cobrás.</p>';
  pintarEventos();
  pintarMAE();
  $("#sim-on").innerHTML = Object.keys(USUARIO.ons).map((k) => `<option>${esc(k)}</option>`).join("") || "<option value=''>Primero cargá una ON abajo</option>";
  const sel = $("#sim-on").value; const p = ESTADO.estado?.precios?.[sel]?.ultimo; if (p && !$("#form-sim").precio.value) $("#form-sim").precio.value = p;
}
$("#sim-on").addEventListener("change", () => { const p = ESTADO.estado?.precios?.[$("#sim-on").value]?.ultimo; if (p) $("#form-sim").precio.value = p; });
$("#form-sim").addEventListener("submit", (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target), on = USUARIO.ons[d.on]; if (!on) return toast("Elegí una ON");
  const precio = aNum(d.precio), lam = on.lamina_minima || 1; let nom = aNum(d.nominales);
  if (!nom) { const cap = aNum(d.capital); if (!cap) return toast("Completá capital o nominales"); nom = Math.floor(cap / (precio / 100) / lam) * lam; }
  const costo = nom * precio / 100, fl = flujo(on, nom, HOY()), total = fl.reduce((s, f) => s + f.total, 0), t = tir(precio, flujo(on, 100, HOY()), HOY());
  $("#sim-resultado").innerHTML = `<div class="card"><div class="grilla">
    <div class="met"><span>Nominales</span><b>${num(nom, 0)}</b></div><div class="met"><span>Invertís</span><b>${num(costo)}</b></div>
    <div class="met"><span>Cobrás en total</span><b>${num(total)}</b></div><div class="met"><span>Ganancia · TIR</span><b>${num(total - costo)} · ${t === null ? "—" : num(t) + "%"}</b></div></div>
    <div class="tabla-scroll"><table><tr><th>Fecha</th><th class="n">Interés</th><th class="n">Amortización</th><th class="n">Total</th></tr>
    ${fl.map((f) => `<tr><td>${fechaLarga(f.fecha)}</td><td class="n">${num(f.interes)}</td><td class="n">${num(f.amortizacion)}</td><td class="n"><b>${num(f.total)}</b></td></tr>`).join("")}</table></div>
    <p class="tenue">En ${esc(on.moneda || "la moneda de la ON")}. Lámina mínima ${num(lam, 0)}. No incluye comisiones ni impuestos.</p></div>`;
});
$("#form-on").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const d = leerForm(ev.target); const flujos = [];
  for (const linea of d.flujos.split("\n").map((l) => l.trim()).filter(Boolean)) {
    const [fecha, i, a] = linea.split(",").map((x) => x.trim());
    if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) return toast(`Fecha inválida: ${fecha}`);
    flujos.push({ fecha, interes: Number(i) || 0, amortizacion: Number(a) || 0 });
  }
  const amort = flujos.reduce((s, f) => s + f.amortizacion, 0);
  if (Math.abs(amort - 100) > 0.01) return toast(`La amortización suma ${amort}%, debería sumar 100%`);
  USUARIO.ons[d.ticker.trim().toUpperCase()] = { emisor: d.emisor, moneda: d.moneda, lamina_minima: aNum(d.lamina) || 1, flujos };
  await put("usuario/ons", USUARIO.ons); ev.target.reset(); pintarCalendario(); toast("ON guardada");
});

// ---------- cartel de recomendación (en cualquier pestaña) ----------
let VISTOS = new Set(), AVISADOS = null;
try { VISTOS = new Set(JSON.parse(localStorage.getItem("mesa_vistos") || "[]")); } catch (_) {}
const guardarVistos = () => { try { localStorage.setItem("mesa_vistos", JSON.stringify([...VISTOS].slice(-200))); } catch (_) {} };
function minutosDesde(fechaP, horaP) {
  if (fechaP !== HOY()) return null;
  const ba = new Date(new Date().toLocaleString("en-US", { timeZone: "America/Argentina/Buenos_Aires" }));
  const [h, m] = String(horaP || "0:0").split(":").map(Number);
  return ba.getHours() * 60 + ba.getMinutes() - (h * 60 + m);
}
function sonar() {
  try { navigator.vibrate?.([200, 100, 200]); } catch (_) {}
  try { const c = new (window.AudioContext || window.webkitAudioContext)(), o = c.createOscillator(), g = c.createGain();
    o.frequency.value = 880; o.connect(g); g.connect(c.destination); g.gain.setValueAtTime(0.15, c.currentTime);
    o.start(); g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + 0.6); o.stop(c.currentTime + 0.6); } catch (_) {}
}
function pintarAviso() {
  const precios = ESTADO.estado?.precios || {};
  // 1) propuestas nuevas del Jefe para decidir  2) consejos de seguimiento importantes de hoy
  const nuevas = PROPS.filter((p) => esPendiente(p) && !VISTOS.has(p.id))
    .sort((a, b) => (b.ranking?.ganancia_mes_pct ?? -99) - (a.ranking?.ganancia_mes_pct ?? -99));
  // 02/11: solo lo tuyo. Las posiciones en papel del Comité y el radar del resto del mercado no te avisan (los usan los agentes).
  const tuyos = new Set([...(USUARIO.cartera || []), ...(USUARIO.lista || [])].map((x) => String(x.ticker || x).toUpperCase()));
  const esTuyo = (tk) => tuyos.has(String(tk).toUpperCase()) || tuyos.has(String(tk).toUpperCase() + "D");
  const consejos = PROPS.filter((p) => p.decision === "aprobada" && esTuyo(p.ticker) && ["salir", "subir_stop", "antes_balance", "cancelar"].includes(p.seguimiento?.consejo?.accion)
    && !VISTOS.has(p.id + "|" + p.seguimiento.consejo.accion)).filter(() => false);  // tu cartera ya tiene su propio cartel
  const radarAltas = radarDelDia().filter((r) => r.severidad === "alta" && esTuyo(r.ticker) && !VISTOS.has("radar|" + HOY() + "|" + r.ticker));
  const box = $("#aviso-global");
  if (!nuevas.length && !consejos.length && !radarAltas.length) { box.style.display = "none"; document.title = "Mesa de dinero"; return; }
  const items = nuevas.map((p) => {
    const pl = p.plan, ult = precios[p.ticker]?.ultimo || p.precio_al_proponer, min = minutosDesde(p.fecha, p.hora);
    const lejos = ult && ult > pl.entrada * 1.01;
    // 19/11: si el límite está debajo del precio, que quede claro que es "comprá solo si baja" (VXX: límite 7.111 con el precio en 7.600)
    if (p.linea === "posicion") return `<div class="aviso-item"><div>${rankTxt(p) ? `<span class="chip verde">${rankTxt(p)}</span> ` : ""}<b>📅 Posición de ${esc(p.meses)} meses: comprar ${esc(p.ticker)}</b> a <b>${num(pl.entrada)}</b>
        · alarma ${num(pl.stop)}${p.cantidad_sugerida ? ` · ${num(p.cantidad_sugerida, 0)} unidades (~$${num(p.monto_sugerido, 0)})` : ""}</div>
      <div class="tenue">${min !== null ? (min < 1 ? "recién" : `hace ${min} min`) : esc(p.hora)} · ${esc((p.resumen_jefe || "").slice(0, 220))}</div>
      <div class="fila-form" style="margin-top:6px"><button class="chico prim" data-ir-prop="${esc(p.id)}">Ver y decidir</button><button class="chico" data-visto="${esc(p.id)}">Entendido</button></div></div>`;
    return `<div class="aviso-item"><div><b>🔔 El Comité sugiere COMPRAR ${esc(p.ticker)}</b> ${lejos ? `<b>solo si baja a ${num(pl.entrada)}</b> (hoy está ${num((ult / pl.entrada - 1) * 100, 1)}% arriba; si no baja, no se compra)` : `con límite <b>${num(pl.entrada)}</b>`}
        · objetivo ${num(pl.objetivo)} · stop ${num(pl.stop)}${p.cantidad_sugerida ? ` · ${num(p.cantidad_sugerida, 0)} unidades` : ""}</div>
      <div class="tenue">${min !== null ? (min < 1 ? "recién" : `hace ${min} min`) : esc(p.hora)} · válida hoy${ult ? ` · ahora ${num(ult)}` : ""}${lejos ? " · <b>el precio se alejó: no lo persigas, dejá la orden límite</b>" : ""}</div>
      <div class="fila-form" style="margin-top:6px"><button class="chico prim" data-ir-prop="${esc(p.id)}">Ver y decidir</button><button class="chico" data-visto="${esc(p.id)}">Entendido</button></div></div>`;
  }).concat(consejos.map((p) => `<div class="aviso-item"><div><b>⚠️ ${esc(p.ticker)}: ${esc(CONSEJO_TXT[p.seguimiento.consejo.accion])}</b></div>
      <div class="tenue">${esc(p.seguimiento.consejo.texto)} (${esc(p.seguimiento.consejo.hora || "")})</div>
      <div class="fila-form" style="margin-top:6px"><button class="chico prim" data-ir-prop="${esc(p.id)}">Ver</button><button class="chico" data-visto="${esc(p.id + "|" + p.seguimiento.consejo.accion)}">Entendido</button></div></div>`))
    .concat(radarAltas.slice(0, 3).map((r) => `<div class="aviso-item"><div><b>📡 Radar: ${esc(r.texto)}</b></div>
      <div class="tenue">${esc(r.conclusion)} · desde las ${esc(r.primera || r.hora)}</div>
      <div class="fila-form" style="margin-top:6px"><button class="chico prim" data-ir-radar="1">Ver análisis</button><button class="chico" data-visto="${esc("radar|" + HOY() + "|" + r.ticker)}">Entendido</button></div></div>`));
  box.innerHTML = items.join("");
  box.style.display = "block";
  document.title = `(${items.length}) Mesa de dinero`;
  const ids = [...nuevas.map((p) => p.id), ...consejos.map((p) => p.id + "|" + p.seguimiento.consejo.accion), ...radarAltas.map((r) => "radar|" + r.ticker)].join(",");
  if (AVISADOS !== null && ids !== AVISADOS && ids) sonar();  // llegó algo nuevo con la web abierta
  AVISADOS = ids;
  box.querySelectorAll("[data-visto]").forEach((b) => b.onclick = () => { VISTOS.add(b.dataset.visto); guardarVistos(); pintarAviso(); });
  box.querySelectorAll("[data-ir-radar]").forEach((b) => b.onclick = () => { irA("propuestas"); setTimeout(() => $("#radar")?.scrollIntoView({ behavior: "smooth" }), 100); });
  box.querySelectorAll("[data-ir-prop]").forEach((b) => b.onclick = () => { irA("propuestas"); setTimeout(() => { const t = document.querySelector(`[data-tarjeta="${b.dataset.irProp}"]`); const d = t?.closest("details.decididas"); if (d) d.open = true; t?.scrollIntoView({ behavior: "smooth", block: "center" }); }, 100); });
}

// ---------- anticipos ----------
function pintarAnticipos() {
  const e = ESTADO.estado || {}, at = e.anticipos || [], li = e.anticipo_lista || {}, es = e.anticipo_estadistica;
  if (!at.length && !(li.lista || []).length && !Object.values(e.anticipo_listas || {}).some((l) => l.activo && (l.lista || []).length)) { $("#anticipos").innerHTML = ""; return; }
  const col = (v) => (v > 0 ? "verde" : "rojo");
  const tablaAt = at.length ? `<p class="tenue">Lo que su acción ya hizo en Nueva York (incluye el pre-market) y el CEDEAR todavía no. ${at.some((a) => a.antes_de_abrir) ? "<b>BYMA todavía no abrió:</b> esto es lo que debería pasar a las 11." : ""}</p>
    <div class="tabla-scroll"><table><tr><th>CEDEAR</th><th class="n">En NY</th><th class="n">CEDEAR</th><th class="n">Le falta</th></tr>
    ${at.slice(0, 12).map((a) => `<tr><td>${estrella(a.ticker, "Anticipo NY")}<span class="link" data-abrir-debate="${esc(a.ticker)}">${esc(a.ticker)}</span></td><td class="n">${pct(a.us, 1)}</td>
      <td class="n">${a.antes_de_abrir ? "<span class='tenue'>sin abrir</span>" : pct(a.cedear, 1)}</td><td class="n" style="color:var(--${col(a.atraso)})"><b>${pct(a.atraso, 1)}</b>${a.spread ? `<br><span class="tenue" style="font-size:12px">${a.no_cubre ? ((a.spread || 0) >= 2 ? "⚠️ poco volumen" : "no cubre la comisión") : `neto ${pct(a.neto, 1)}`}</span>` : ""}</td></tr>`).join("")}</table></div>
    ${at.some((a) => a.spread) ? '<p class="tenue">Neto = lo que queda después de la comisión (1,2%) y la diferencia entre compra y venta. "Poco volumen": opera tan poco que comprás caro y vendés barato, y esa diferencia se come la ganancia.</p>' : ""}` : "";
  const p = li.prueba || {}, prons = (e.pronosticos || []).filter((x) => x.origen === "anticipador");
  const resumenDia = (l) => { const ok = l.filter((x) => x.estado === "se_dio").length, mal = l.filter((x) => ["fallo", "no_se_dio"].includes(x.estado)).length,
    va = l.filter((x) => ["en_curso", "esperando"].includes(x.estado)).length; return `${l.length} sugerido${l.length > 1 ? "s" : ""}${ok ? ` · ✅ ${ok}` : ""}${mal ? ` · ❌ ${mal}` : ""}${va ? ` · ⏳ ${va}` : ""}`; };
  const filaAnt = (tk, pr, extra) => { const [c, eq] = pr ? ESTADO_PRON[pr.estado] || ["", ""] : ["", ""];
    const pl = extra.plan;
    const planTxt = pl && extra.cara ? `<div class="plan-ant">❌ <b>Entrada cara: no se compra.</b>${pl.entrada_razonable ? ` Razonable: <b>$${num(pl.entrada_razonable)}</b> o menos.` : ""}</div>`
      : pl ? `<div class="plan-ant">🛒 Comprar hasta <b>$${num(pl.entrada)}</b> · 🎯 <b>$${num(pl.objetivo)}</b> (+${num(pl.objetivo_pct || 5, 0)}%) · 🛟 stop <b>$${num(pl.stop)}</b> (${pct(pl.stop_pct, 1)})${extra.vence ? ` · ⏱️ mantener hasta el <b>${esc(fecha(extra.vence))}</b>` : ""}</div>` : "";
    const cortoTxt = extra.corto ? '<div class="tenue">⚡ Corto plazo (1 semana): no es una propuesta para comprar sola, solo confirma otras ideas.</div>' : "";
    return `<div class="agente"><b>${extra.prioridad ? `<span class="prio">#${extra.prioridad}</span> ` : ""}${estrella(tk, "Anticipador")}<span class="link" data-abrir-debate="${esc(tk)}">${esc(tk)}</span>${extra.prob ? `<br><span class="tenue">${num(extra.prob * 100, 0)}%</span>` : ""}</b>
      <span>${extra.corto ? cortoTxt : planTxt}${extra.txt ? esc(extra.txt) : ""}${extra.fr ? ' <span class="chip rojo">entre los más débiles: pesa la mitad</span>' : ""}${pr ? `${extra.txt ? "<br>" : ""}<span class="chip ${c}">${eq}</span> ${pr.ref ? `desde ${num(pr.ref)}: va ${pct(pr.ahora_pct, 1)}, mejor ${pct(pr.mejor, 1)}` : ""}` : ""}</span></div>`; };
  // la lista vigente (la del último cierre, para hoy y los próximos días) + las de días anteriores con su resultado
  const dias = [];
  if ((li.lista || []).length) {
    const l = li.lista.slice(0, 10), prs = l.map((x) => prons.find((y) => y.ticker === x.ticker && y.fecha === li.fecha)).filter(Boolean);
    const tarde = new Date().getHours() >= 17;
    dias.push([li.fecha, (li.fecha === HOY() ? "📌 Para la próxima rueda · lista de hoy al cierre"
      : `📌 Vigente · lista armada el ${esc(tituloDia(li.fecha).toLowerCase())} al cierre${tarde ? " (la de hoy se arma ~17:45)" : ""}`), resumenDia(prs.length ? prs : l),
      l.slice().sort((a, b) => (a.prioridad || 99) - (b.prioridad || 99)).map((x) => filaAnt(x.ticker, prons.find((y) => y.ticker === x.ticker && y.fecha === li.fecha), { prob: x.prob, txt: (x.razones || []).join(" · ") || "combinación de precursores", fr: x.fr_contra, plan: x.plan, vence: x.vence, prioridad: x.prioridad, corto: x.corto, cara: x.entrada_cara })).join("")]);
  }
  const otras = {}; prons.filter((x) => x.fecha !== li.fecha).forEach((x) => (otras[x.fecha] ||= []).push(x));
  Object.keys(otras).sort().reverse().slice(0, 6).forEach((f) => { const l = otras[f].sort((a, b) => (b.mejor || 0) - (a.mejor || 0));
    dias.push([f, `Sugeridos el ${esc(tituloDia(f).toLowerCase())}`, resumenDia(l), l.map((x) => filaAnt(x.ticker, x, { prob: x.prob })).join("")]); });
  const tablaLi = dias.length ? `<details class="corto-plazo"><summary><b>⚡ Anticipador de CEDEARs · corto plazo (1 semana)</b> <span class="tenue">· solo confirma otras ideas, no es para comprar sola</span></summary><p class="tenue" style="margin-top:10px"><b>Para los próximos días:</b> papeles con las señales que suelen aparecer antes de una suba de 5% o más en la semana.
      ${p.base_pct ? `En la prueba con datos que no vio, de cada 100 marcados subieron así ${num(p.top10_pct, 0)}, contra ${num(p.base_pct, 0)} al azar.` : ""}${li.activo ? "" : " (todavía no supera la prueba: solo informativo)"}</p>
    ${dias.map(([f, tit, res, filas], k) => `<details class="dia-pron" ${k === 0 ? "open" : ""}><summary><b>${tit}</b> <span class="tenue">· ${res}</span></summary>${filas}</details>`).join("")}
    <p><button class="chico" data-ir-pron="anticipador">📋 Ver todos los pronósticos del Anticipador</button></p></details>` : "";
  const pl = es?.plazos?.al_cierre;
  const est = pl?.casos ? `<p class="tenue" style="margin-top:8px">Estadística propia de los anticipos (desde ${esc(fecha(es.desde))}): acertaron ${num(pl.aciertos / pl.casos * 100, 0)}% de ${pl.casos}, ${pct(pl.suma_ret / pl.casos, 2)} promedio hasta el cierre.</p>` : "";
  // Anticipador ARG y Mundo: solo si pasaron su examen con la historia
  const NOM_EXTRA = { anticipador_arg: "🇦🇷 Anticipador ARG (acciones argentinas)", anticipador_mundo: "🌍 Anticipador Mundo (CEDEARs con lo que pasa en el mundo)" };
  const extras = Object.entries(e.anticipo_listas || {}).filter(([, l]) => l.activo && (l.lista || []).length).map(([ag, l]) => {
    const pr2 = (e.pronosticos || []).filter((x) => x.origen === ag);
    const filas = l.lista.slice(0, 10).sort((a, b) => (a.prioridad || 99) - (b.prioridad || 99)).map((x) => filaAnt(x.ticker, pr2.find((y) => y.ticker === x.ticker && y.fecha === l.fecha), { prob: x.prob, txt: (x.razones || []).join(" · "), fr: x.fr_contra, plan: x.plan, vence: x.vence, prioridad: x.prioridad, corto: x.corto, cara: x.entrada_cara })).join("");
    const pp = l.prueba || {};
    return `<details class="dia-pron" open><summary><b>${NOM_EXTRA[ag] || ag}</b> <span class="tenue">· lista del ${esc(tituloDia(l.fecha || "").toLowerCase())} · ${l.lista.length} ${(l.horizonte || 5) > 5 ? `a ${l.horizonte} ruedas` : "para los próximos días"}${pp.top10_pct ? ` · en el examen ${num(pp.top10_pct, 0)} de cada 100 subieron ${num(l.meta || 5, 0)}% (al azar ${num(pp.base_pct, 0)})` : ""}</span></summary>${filas}
      <p><button class="chico" data-ir-pron="${ag}">📋 Ver sus pronósticos</button></p></details>`; }).join("");
  // día volátil: qué modelo se usó (capacitación para tiempos volátiles)
  const vols = [li, ...Object.values(e.anticipo_listas || {})].map((l) => l && l.volatil).filter((v) => v && v.hoy);
  const volTxt = vols.length ? `<p class="aviso-vol">⚡ <b>Día volátil</b> (${esc(vols[0].por || "")}). ${vols.some((v) => v.especialista) ? "Donde ganó el examen se usa el especialista entrenado solo con días así." : "Los modelos de siempre son los que mejor andan en días así."}</p>` : "";
  $("#anticipos").innerHTML = `<h2>⏩ Anticipos <span class="hora">· ${esc(e.hora || "")}</span></h2><div class="card eco">${volTxt}${extras || '<p class="tenue">Hoy los anticipadores de 2 a 4 semanas no marcan nada nuevo.</p>'}${tablaLi}${tablaAt ? `<details class="corto-plazo"><summary><b>🌙 Anticipo NY · en el día</b> <span class="tenue">· CEDEARs que todavía no copiaron a Nueva York</span></summary>${tablaAt}</details>` : ""}${est}</div>`;
}

// 29/12: noticias de los últimos 100 días sobre quien tiene que pagar (mesa/agentes/noticias_pagador.py)
// 31/12: el visto del supervisor y del auditor en los bonos de provincias (mesa/agentes/provincias.py)
function controlProvincia(x) {
  const c = x.control; if (!c) return "";
  const min = x.lamina_minima ? `Mínimo ${num(x.lamina_minima, 0)} nominales. ` : "Mínimo sin confirmar: miralo en tu bróker. ";
  const mala = `Si el riesgo país sube 400 puntos, en un año quedarías cerca de ${c.si_sube_riesgo > 0 ? "+" : ""}${num(c.si_sube_riesgo, 1)}%.`;
  return c.ok ? `<p>✅ <b>Supervisor y auditor de acuerdo.</b> <span class="tenue">${min}${mala}</span></p>`
    : `<p>⏸ <b>Por ahora no:</b> ${esc([...c.supervisor, ...c.auditor].join("; "))}. <span class="tenue">${min}${mala}</span></p>`;
}
function noticiasPagador(x, corto) {
  const n = x.noticias; if (!n) return "";
  if (n.serias?.length) return `<div class="aviso-vol">⚠️ <b>Noticias serias:</b> ${n.serias.slice(0, corto ? 1 : 4).map((t) => { const u = /^https?:/.test(t.link || "") ? t.link : "";
    const txt = `«${esc(t.titulo)}»`; return `${u ? `<a href="${esc(u)}" target="_blank" rel="noopener">${txt}</a>` : txt} <span class="tenue">(${esc(t.motivo)}${t.fecha ? ", " + esc(fecha(t.fecha)) : ""})</span>`; }).join("<br>")}</div>`;
  if (corto) return "";
  return `<p class="tenue">${n.revisado && n.n ? "Noticias de 100 días: no encontré nada serio sobre su capacidad de pago." : "Noticias: no encontré titulares o no se pudieron leer. Buscalas antes de comprar."}</p>`;
}
// 29/12 (Clau): poner un monto y ver qué ONs hay, cuándo pagan y cuánto. Las cuentas están en ons.js
const CALC_ON = { monto: "2000", tengo: "USD", paga: "USD", elegidas: null };
function pintarCalcON() {
  const box = $("#calc-on-res"); if (!box) return;
  const r = ESTADO.estado?.renta_fija || {}, mep = ESTADO.estado?.indicadores?.mep_al30, ars = CALC_ON.paga === "ARS";
  const lista = (ars ? r.pesos : r.ons) || [], ingresado = aNum(CALC_ON.monto) || 0;
  const usd = (v) => (ars ? "$ " + num(v, 0) : "US$ " + num(v, 2));
  if (!lista.length) { box.innerHTML = `<p class="tenue">Hoy no hay opciones que pasen los filtros en ${ars ? "pesos" : "dólares"}.</p>`; return; }
  if (!(ingresado > 0)) { box.innerHTML = '<p class="tenue">Poné un monto.</p>'; return; }
  if (CALC_ON.tengo !== CALC_ON.paga && !mep) { box.innerHTML = '<p class="tenue">Falta el dólar MEP de hoy para convertir. Poné el monto en la misma moneda en que paga.</p>'; return; }
  const monto = CALC_ON.tengo === CALC_ON.paga ? ingresado : ars ? ingresado * mep : ingresado / mep, desde = r.liquida || r.fecha;
  const eleg = CALC_ON.elegidas || lista.filter((x) => !x.parecidas?.demasiado && !x.noticias?.grave).slice(0, 3).map((x) => x.ticker);
  const fila = (x) => { const c = calcularON(x, monto), p12 = cobros12m(c.pagos, desde);
    const cuando = p12.map((p) => `${esc(fecha(p.fecha))}/${esc(p.fecha.slice(2, 4))}: ${p.a_definir ? "según la tasa" : `<b>${(x.tasa_txt ? "≈ " : "") + usd(p.total)}</b>${p.amortizacion ? " (incluye capital)" : ""}`}`).join(" · ");
    const q = x.parecidas;
    return `<div class="on-op"><label class="check"><input type="checkbox" data-on="${esc(x.ticker)}" ${eleg.includes(x.ticker) ? "checked" : ""}> <b>${esc(x.ticker)}</b> <span class="tenue">· ${esc(x.descripcion || x.emisor)}</span></label>
      <p><span class="chip ${q?.demasiado ? "amar" : "verde"}">TIR ${num(x.tir, 1)}%</span> <span class="tenue">vence ${esc(fecha(x.vence))}/${esc(x.vence.slice(0, 4))}</span></p>
      ${c.alcanza ? `<p>Comprás <b>${num(c.nominales, 0)} nominales</b> por ${usd(c.costo)}. En 12 meses: ${cuando || "sin pagos"}</p>${x.grupo === "ons" && !x.lamina_minima ? `<p class="tenue">Mínimo sin confirmar (suele ser 1.000 nominales o más): miralo en tu bróker.</p>` : ""}` : `<p class="tenue">No alcanza: el mínimo sale ${usd(c.minimo)}.</p>`}
      ${q?.demasiado ? `<p class="aviso-vol">⚠️ Rinde ${num(q.diferencia, 1)} puntos más que ${q.n} parecidas (${num(q.mediana, 1)}%): el mercado le ve más riesgo.</p>` : ""}${noticiasPagador(x, true)}</div>`; };
  const cal = calendarioON(lista.filter((x) => eleg.includes(x.ticker)), monto, desde), no = cal.det.filter((d) => !d.alcanza).map((d) => d.ticker);
  const tot = cal.meses.reduce((a, m) => a + m.total, 0);
  box.innerHTML = `<h3>Si ponés todo en una</h3>${lista.map(fila).join("")}
    <h3>Si repartís entre las marcadas</h3>${cal.det.length ? `<p>${usd(cal.parte)} en cada una de ${cal.det.length}. En 12 meses cobrás <b>${usd(tot)}</b>.</p>` : '<p class="tenue">Marcá al menos una.</p>'}
    ${no.length ? `<p class="aviso-vol">No llegás al mínimo de ${esc(no.join(", "))}: esa parte queda sin invertir.</p>` : ""}
    ${cal.meses.length ? `<div class="tabla-scroll"><table><tr><th>Mes</th><th>Paga</th><th class="n">Cobrás</th></tr>${cal.meses.map((m) => `<tr><td>${esc(m.mes.slice(5))}/${esc(m.mes.slice(0, 4))}</td><td>${esc(m.de.join(", "))}</td><td class="n"><b>${usd(m.total)}</b></td></tr>`).join("")}</table></div>` : ""}
    <p class="tenue">Incluye ~0,6% de comisión de compra. Precio del ${esc(fecha(r.fecha))}. Los cobros suponen que la empresa paga.</p>`;
  box.querySelectorAll("[data-on]").forEach((b) => b.onchange = () => {
    CALC_ON.elegidas = [...box.querySelectorAll("[data-on]:checked")].map((i) => i.dataset.on); pintarCalcON(); });
}
function engancharCalcON() {
  const f = $("#calc-on"); if (!f) return;
  f.onsubmit = (ev) => ev.preventDefault();
  f.oninput = () => { const d = leerForm(f); if (d.paga !== CALC_ON.paga) CALC_ON.elegidas = null; Object.assign(CALC_ON, d); pintarCalcON(); };
  pintarCalcON();
}

// ---------- renta fija para cobrar: ONs y bonos con cronograma ----------
function pintarRentaFija() {
  const r = ESTADO.estado?.renta_fija || {}, l = [...(r.ons || []), ...(r.provincias || []), ...(r.soberanos || []), ...(r.pesos || [])];
  if (!l.length) { $("#renta-fija").innerHTML = ""; return; }
  const card = (x) => { const e = x.ejemplo || {}, ars = x.grupo === "pesos";
    const usd = (v) => (ars ? "$ " + num(v, 0) : "US$ " + num(v, 2));
    const FREC = { mensual: "paga todos los meses", trimestral: "paga cada 3 meses", cuatrimestral: "paga cada 4 meses", semestral: "paga cada 6 meses", anual: "paga una vez por año", "pago único al vencimiento": "paga todo junto al vencimiento",
      irregular: x.pagos_por_anio ? `paga ${x.pagos_por_anio} veces en el próximo año` : "paga en fechas irregulares" };
    const vari = x.tasa === "variable" || x.tasa === "dual";  // 11/12: con tasa variable los cupones son estimados
    const filas = (e.pagos || []).slice(0, 24).map((p) => `<tr><td>${esc(fecha(p.fecha))}/${esc(p.fecha.slice(2, 4))}</td><td class="n">${p.a_definir ? '<span class="tenue">según la tasa</span>' : (vari && p.renta ? "≈ " : "") + usd(p.renta)}</td><td class="n">${p.amortizacion ? usd(p.amortizacion) : "—"}</td><td class="n"><b>${p.a_definir && !p.amortizacion ? "—" : usd(p.total)}</b></td></tr>`).join("");
    return `<details class="dia-pron"><summary><b>${esc(x.ticker)}</b> <span class="tenue">· ${esc(x.descripcion || x.emisor)}</span><br>
      <span class="chip ${x.tir >= 10 ? "amar" : "verde"}">TIR ${num(x.tir, 1)}%</span> <span class="chip">${esc(FREC[x.frecuencia] || x.frecuencia || "")}</span> ${x.tasa && x.tasa !== "fija" ? `<span class="chip">tasa ${esc(x.tasa)}</span>` : ""} <span class="tenue">vence ${esc(fecha(x.vence))}/${esc(x.vence.slice(0, 4))} · próximo pago ${esc(fecha(x.proximo.fecha))}</span></summary>
      <p class="tenue">Precio de venta hoy <b>${ars ? "$ " + num(x.precio, 2) : "US$ " + num(x.precio, 2)}</b> cada 100 nominales${ars ? " (en pesos)" : " (MEP, línea D)"}. Riesgo ${esc(x.riesgo)}. ${x.tasa_txt ? esc(x.tasa_txt) + "." : ""} ${x.ya_tenes ? "<b>Ya lo tenés.</b>" : ""}
      ${x.grupo === "ons" ? `${x.ley ? `Ley: ${esc(x.ley)}. ` : ""}${x.lamina_minima ? `Mínimo ${num(x.lamina_minima, 0)} nominales. ` : "Mínimo sin confirmar: miralo en tu bróker. "}${x.parecidas ? `Contra ${x.parecidas.n} parecidas (rinden ${num(x.parecidas.mediana, 1)}%): ${num(Math.abs(x.parecidas.diferencia), 1)} puntos ${x.parecidas.diferencia >= 0 ? "más" : "menos"}${x.parecidas.demasiado ? ". <b>⚠️ Rinde demasiado: preguntate por qué</b>" : ""}.` : ""}` : ""}
      ${x.tasa_txt ? "" : `Rinde ${num(x.renta_actual_pct, 1)}% por año solo en cupones; la TIR suma además la diferencia hasta cobrar los 100 al final.`}</p>
      ${controlProvincia(x)}${noticiasPagador(x)}
      <p><b>Con ${usd(e.monto)}</b> comprás unos <b>${num(e.nominales, 0)} nominales</b> (${usd(e.costo)}, más ~0,6% de comisión). En los próximos 12 meses cobrás <b>${usd(e.cobras_12m)}</b>; hasta el final, <b>${usd(e.cobras_total)}</b>.</p>
      <div class="tabla-scroll"><table><tr><th>Fecha</th><th class="n">Renta</th><th class="n">Amortización</th><th class="n">Cobrás</th></tr>${filas}</table></div></details>`; };
  $("#renta-fija").innerHTML = `<h2>💵 Para cobrar · ONs y bonos <span class="hora">· ${esc(fecha(r.fecha))}</span></h2><div class="card eco">
    <p class="tenue">En dólares y en pesos, con pagos mensuales, trimestrales o semestrales, que vencen entre 6 meses y 6 años (las ONs en dólares, hasta 7), con buena liquidez y sin bajas de calificación. Uno por empresa.
    El cronograma es el oficial (MAE), cada 100 nominales; abajo, lo que cobrás con US$ 1.000 o el mínimo de compra (o $ 1.000.000 en pesos). ${r.aptos ? `Pasaron ${r.aptos} de ${r.analizados} con cronograma.` : ""}</p>
    <details class="dia-pron" open><summary><b>🧮 ¿Cuánto querés invertir en ONs?</b></summary>
      <form id="calc-on" class="pila"><label>Monto <input name="monto" inputmode="decimal" value="${esc(CALC_ON.monto)}"></label>
      <label>Tengo <select name="tengo"><option value="USD" ${CALC_ON.tengo === "USD" ? "selected" : ""}>dólares MEP</option><option value="ARS" ${CALC_ON.tengo === "ARS" ? "selected" : ""}>pesos</option></select></label>
      <label>Que pague en <select name="paga"><option value="USD" ${CALC_ON.paga === "USD" ? "selected" : ""}>dólares</option><option value="ARS" ${CALC_ON.paga === "ARS" ? "selected" : ""}>pesos</option></select></label></form><div id="calc-on-res"></div></details>
    ${(r.ons || []).length ? "<h3>Obligaciones negociables (empresas)</h3>" + r.ons.map(card).join("") : ""}
    ${(r.provincias || []).length ? `<h3>Bonos de provincias</h3><p class="tenue">Vencen hasta en 9 años y se mueven con el riesgo país. La mesa te avisa solo si el supervisor y el auditor dan el ok.</p>` + r.provincias.map(card).join("") : ""}
    ${(r.soberanos || []).length ? "<h3>Bonos del Tesoro</h3>" + r.soberanos.map(card).join("") : ""}
    ${(r.lecaps || []).length ? `<h3>En pesos, pago único (LECAP y BONCAP)</h3><p class="tenue">Tasa fija: pagan todo junto al vencimiento. TEM = lo que rinde por mes.
      ${r.lecaps[0].inflacion_mensual_esperada != null ? `Inflación esperada (REM del BCRA): <b>${num(r.lecaps[0].inflacion_mensual_esperada, 2)}% por mes</b>. Si la TEM le gana, ganás contra la inflación.` : ""}</p>
      <div class="tabla-scroll"><table><tr><th>Letra</th><th>Vence</th><th class="n">Precio</th><th class="n">TEM</th><th class="n">TIR</th><th class="n">Con $ 1.000.000 cobrás</th></tr>
      ${r.lecaps.map((x) => `<tr><td><b>${esc(x.ticker)}</b><br><span class="tenue">${esc(x.tipo)}</span></td><td>${esc(fecha(x.vence))}/${esc(x.vence.slice(2, 4))}<br><span class="tenue">${x.dias} días</span></td>
        <td class="n">${num(x.precio, 2)}</td><td class="n"><b>${num(x.tem, 2)}%</b>${x.le_gana != null ? `<br><span class="chip ${x.le_gana >= 0 ? "verde" : "rojo"}">${x.le_gana >= 0 ? "le gana" : "pierde"} ${num(Math.abs(x.le_gana), 2)}</span>` : ""}</td>
        <td class="n">${num(x.tir, 1)}%</td><td class="n">$ ${num(x.ejemplo.cobras, 0)}<br><span class="tenue">ganás $ ${num(x.ejemplo.ganas, 0)}</span></td></tr>`).join("")}</table></div>
      ${(r.lecaps_sin_tasa || []).length ? `<p class="tenue">Sin calcular (BYMA no publica su tasa): ${esc(r.lecaps_sin_tasa.join(", "))}.</p>` : ""}` : ""}
    ${(r.pesos || []).length ? `<h3>En pesos</h3><p class="tenue">Rinden en pesos: para que te convenga, la TIR tiene que ganarle a la inflación esperada. Ejemplo con $ 1.000.000.</p>` + r.pesos.map(card).join("") : ""}
    <p class="tenue">TIR = lo que rinde por año si lo tenés hasta el final y cobrás todo. Más TIR = más riesgo: el mercado pide más porque duda más de que pague.</p></div>`;
  engancharCalcON();
}

// ---------- radar del mercado ----------
const TIPO_RADAR = { volumen: "volumen anormal", precio: "movimiento fuerte", adr: "ADR despegado", macro: "macro" };
// radar del día: lo más nuevo arriba; al día siguiente se limpia solo (hasta la primera ronda del día)
const radarDelDia = () => (ESTADO.estado?.fecha === HOY() ? ESTADO.estado?.radar || [] : [])
  .slice().sort((a, b) => String(b.primera || b.hora || "").localeCompare(String(a.primera || a.hora || "")));
function pintarRadar() {
  const rs = radarDelDia();
  if (!rs.length) { $("#radar").innerHTML = ""; return; }
  $("#radar").innerHTML = `<h2>📡 Radar del mercado <span class="hora">· ${esc(ESTADO.estado?.hora || "")}</span></h2>
    <p class="tenue">Todo lo anormal que vieron los analistas en esta ronda, con su análisis.</p>` + rs.map((r) => `
    <details class="grupo radar ${r.severidad}"><summary><span class="chip ${r.severidad === "alta" ? "rojo" : "amar"}">${r.severidad === "alta" ? "Alta" : "Media"}</span>
      ${r.grupo !== "macro" ? estrella(r.ticker, "Radar") : ""}<b>${esc(r.ticker)}</b> <span class="tenue">${(r.tipos || [r.tipo]).map((t) => TIPO_RADAR[t] || t).join(" + ")} · desde las ${esc(r.primera || r.hora)}</span></summary>
      <p>${esc(r.texto)}</p>
      <p><b>¿Qué pasa?</b> ${esc(r.conclusion)}</p>
      ${r.grupo !== "macro" ? `<p class="tenue">${esc(r.lectura)} (${r.favor} a favor, ${r.contra} en contra)</p>` : ""}
      ${(r.opiniones || []).map((o) => `<div class="agente"><b>${esc(o.agente)}</b><span><span class="chip ${o.dir > 0 ? "verde" : o.dir < 0 ? "rojo" : ""}">${o.dir > 0 ? "▲" : o.dir < 0 ? "▼" : "="}</span> ${esc(o.texto)}</span></div>`).join("")}
      ${(r.noticias || []).length ? `<p class="tenue"><b>Noticias:</b></p>${r.noticias.map((n) => `<p class="tenue">• ${n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener">${esc(n.titulo)}</a>` : esc(n.titulo)}</p>`).join("")}` : ""}
      ${(r.eventos || []).map((e) => `<p class="tenue">📅 ${esc(fecha(e.fecha))}: ${esc(e.nombre)}</p>`).join("")}
      ${r.grupo !== "macro" ? `<button class="chico" data-abrir-debate="${esc(r.ticker)}">Ver debate completo</button>` : ""}
    </details>`).join("");
}

// ---------- economista ----------
const CAT_ECO = { acciones: "Acciones locales", bancos: "Bancos", energia: "Energía", utilities: "Servicios públicos", bonos_usd: "Bonos en dólares", cedears: "CEDEARs", pesos: "Pesos" };
function pintarEconomista() {
  const r = ESTADO.estado?.economista;
  if (!r) { $("#economista").innerHTML = ""; return; }
  const inc = Object.entries(r.inclinacion || {}).sort((a, b) => b[1] - a[1]);
  $("#economista").innerHTML = `<div class="card eco"><div class="fila"><b>🎓 La clase del Economista</b><span class="tenue">${esc(fecha(r.fecha))}</span></div>
    <p style="font-weight:600;margin:8px 0">${esc(r.titulo)}</p>
    <div class="tiras">${inc.map(([k, v]) => `<span class="chip ${v >= 0.4 ? "verde" : v <= -0.4 ? "rojo" : ""}">${esc(CAT_ECO[k] || k)} ${v > 0 ? "▲" : v < 0 ? "▼" : "="}</span>`).join("")}</div>
    ${(r.clase || []).map((x) => `<p>${esc(x)}</p>`).join("")}
    ${(r.ensena || []).length ? `<p class="tenue"><b>Lo que les enseña hoy al resto:</b></p>${r.ensena.map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}` : ""}
    <p class="tenue">${r.ensenanza_activa ? "Así ajusta a la mesa: a las señales de los demás que van con este contexto se les cree hasta 25% más, y a las que van en contra, hasta 25% menos." : "⏸ " + esc(r.ensenanza_motivo || "Su enseñanza está en pausa hasta que la historia muestre que sirve.")}</p></div>`;
}

// 05/11: Wall Street en vivo (la lectura de la rueda de Nueva York, solo información)
function pintarWsVivo() {
  const r = ESTADO.estado?.ws_vivo, el = $("#ws-vivo");
  if (!el) return;
  if (!r || !r.lineas?.length) { el.innerHTML = ""; return; }
  el.innerHTML = `<details class="card eco"><summary><div class="fila"><b>🗽 Wall Street ahora</b><span class="chip ${r.color}">${esc(r.titulo)}</span></div></summary>
    ${r.lineas.map((x) => `<p>${esc(x)}</p>`).join("")}
    ${(r.titulares || []).length ? `<p class="tenue"><b>Titulares:</b></p>${r.titulares.map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}` : ""}
    <p class="tenue">${esc(r.nota)} Hora de Nueva York ${esc(r.hora_ny)}.</p></details>`;
}

// 12/11: agente asimétrico (idea de Franco Tealdi): cuánto ganás si sale bien vs cuánto perdés si sale mal
function pintarAsimetria() {
  const r = ESTADO.estado?.asimetria, el = $("#asimetria");
  if (!el) return;
  if (!r || !r.filas?.length) { el.innerHTML = ""; return; }
  const c = (x) => `<td class="n" style="color:${x < 0 ? "var(--rojo, #e5534b)" : "var(--verde, #3fb950)"}">${x > 0 ? "+" : ""}${num(x, 1)}%</td>`;
  const filas = [...r.filas].sort((a, b) => (b.ratio || 0) - (a.ratio || 0));
  el.innerHTML = `<details class="card eco"><summary><div class="fila"><b>⚖️ Asimetría en bonos en dólares</b><span class="tenue">${esc(r.resumen)}</span></div></summary>
    <p class="tenue">Comprás hoy y vendés el ${esc(fecha(r.salida))}, después de las elecciones de 2027. Contás lo que cobrás en el medio más el precio de venta según la paridad de salida (escenarios de IEB Research): <b>positivo</b>, Milei reelecto y la deuda va a paridad 90%; <b>negativo</b>, gana un candidato menos pro-mercado y hay reestructuración amistosa por falta de dólares, paridad 50%; <b>extremo</b>, no hay voluntad de pago, paridad 35%. Retorno en dólares.</p>
    <div class="tabla-scroll"><table><tr><th>Bono</th><th class="n">Precio</th><th class="n">Paridad</th><th class="n">Extremo<br><span class="tenue">no pagan · 35%</span></th><th class="n">Negativo<br><span class="tenue">reestruct. · 50%</span></th><th class="n">Positivo<br><span class="tenue">reelección · 90%</span></th><th class="n">Crisis 2022<br><span class="tenue">20%</span></th><th class="n">Gana/pierde</th></tr>
    ${filas.map((f) => `<tr><td><b>${esc(f.ticker)}</b>${f.lo_tenes ? " ⭐" : ""}</td><td class="n">${num(f.precio, 2)}</td><td class="n">${f.paridad == null ? "—" : num(f.paridad, 1) + "%"}</td>
      ${c(f.escenarios.pesimista)}${c(f.escenarios.reestructuracion)}${c(f.escenarios.optimista)}${c(f.escenarios.crisis)}<td class="n"><span class="chip ${f.color}">${f.ratio ? num(f.ratio, 1) + " a 1" : "sin riesgo"}</span></td></tr>`).join("")}</table></div>
    <p class="tenue"><b>Con la historia:</b> ${esc(r.historia || "")} La columna "Crisis 2022" es lo que pasaría si vuelve el piso real de julio de 2022 (paridad 20%).</p>
    <p class="tenue">⭐ = lo tenés. La regla: buscar mucho para ganar y poco para perder; 3 a 1 o más es asimétrico (una ganancia compensa tres pérdidas). Cuanto más bajan los bonos, mejor se pone. Solo información: no vota ni propone compras.</p></details>`;
}

// 23/12: bonos CER sin cupón: TIR real, duración y desvío contra los vecinos de plazo. Solo información.
function tablaCer(filas) {
  if (!(filas || []).length) return "";
  const sg = (x) => (x > 0 ? "+" : "") + num(x, 2);
  const chip = (f) => !f.opero ? `<span class="tenue">no operó</span>` : f.desvio == null ? `<span class="tenue">sin comparar</span>`
    : `<span class="chip ${f.estado === "barato" ? "verde" : f.estado === "caro" ? "rojo" : "amar"}">${sg(f.desvio)} ${esc(f.estado)}</span>`;
  return `<p class="tenue" style="margin-top:8px"><b>Bonos CER sin cupón:</b> cuánto rinden por encima de la inflación</p><div class="tabla-scroll"><table><tr><th>Bono</th><th class="n">TIR real</th><th>Contra vecinos</th><th class="n">Cambio</th><th class="n">Duración (años)</th><th>Vence</th></tr>
    ${filas.map((f) => `<tr><td>${esc(f.ticker)}</td><td class="n"><b>${num(f.tir_real_pct, 2)}%</b></td><td style="white-space:nowrap">${chip(f)}</td><td class="n">${f.cambio_tir == null ? "—" : sg(f.cambio_tir)}</td><td class="n">${num(f.duracion, 2)}</td><td>${esc(fechaLarga(f.vence))}</td></tr>`).join("")}</table></div>
    <p class="tenue">"Barato" = rinde al menos 0,3 puntos más que los bonos de plazo parecido. Ojo: si un vecino está muy caro, el de al lado parece barato. Sirve para elegir entre dos CER si ya ibas a comprar: en la prueba (junio a diciembre de 2026) la ventaja fue de 0,46% en un mes y no paga el costo de rotar.</p>`;
}

// 23/12: los 6 pasos de las tasas (Fed, curva, 10 años, prima, crédito, riesgo país). Solo información.
function seisPasos(r) {
  if (!(r?.pasos || []).length) return "";
  return `<details class="card eco"><summary><div class="fila"><b>🪜 Los 6 pasos de las tasas</b><span class="tenue">${esc(fecha(r.fecha))}</span></div><span class="tenue">${esc(r.resumen)}</span></summary>
    ${r.pasos.map((p) => `<p><b>${esc(p.n)}. ${esc(p.nombre)}</b> <span class="chip ${esc(p.color)}">${esc(p.titulo)}</span><br>${esc(p.texto)}${p.fecha ? ` <span class="tenue">(dato del ${esc(fecha(p.fecha))})</span>` : ""}</p>`).join("")}
    <p class="tenue">Verde = ayuda a los bonos, rojo = en contra. Fuentes gratis: Tesoro de EE.UU., Fed de Nueva York, Yahoo y argentinadatos. Se actualiza al cierre. Solo información: no vota, y estas señales todavía no se probaron con la historia.</p></details>`;
}

// 12/11: dólar, tasas e inflación esperada (banda, dólar futuro, CER contra LECAP)
function pintarCurvas() {
  const r = ESTADO.estado?.curvas, el = $("#curvas");
  if (!el) return;
  if (!r || !(r.lineas || []).length) { el.innerHTML = seisPasos(r?.seis_pasos); return; }
  const b = r.banda, ca = r.carry;
  const chip = ca ? `<span class="chip ${ca.diferencia > 0.3 ? "verde" : ca.diferencia < -0.3 ? "rojo" : "amar"}">Pesos ${ca.diferencia > 0.3 ? "rinden más" : ca.diferencia < -0.3 ? "pierden contra el dólar" : "≈ dólar"}</span>` : "";
  el.innerHTML = `<details class="card eco"><summary><div class="fila"><b>🧭 Dólar, tasas e inflación esperada</b>${chip}</div>
    ${b ? `<span class="tenue">Dólar mayorista ${num(b.a3500)} · techo de la banda ${num(b.techo)} (${num(b.distancia_pct, 1)}% arriba)</span>` : ""}</summary>
    ${r.lineas.map((x) => `<p>${esc(x)}</p>`).join("")}
    ${(r.futuros || []).length ? `<p class="tenue" style="margin-top:8px"><b>Dólar futuro (A3):</b> cuánta devaluación espera el mercado</p><div class="tabla-scroll"><table><tr><th>Mes</th><th class="n">Precio</th><th class="n">Devaluación total</th><th class="n">Por mes</th></tr>
      ${r.futuros.map((f) => `<tr><td>${esc(f.contrato.slice(3, 5))}/${esc(f.contrato.slice(7))}</td><td class="n">${num(f.precio)}</td><td class="n">${num(f.devaluacion_total_pct, 1)}%</td><td class="n">${num(f.devaluacion_mensual_pct, 2)}%</td></tr>`).join("")}</table></div>` : ""}
    ${(r.breakeven || []).length ? `<p class="tenue" style="margin-top:8px"><b>Inflación que espera el mercado</b> (LECAP contra bono CER de plazo parecido)</p><div class="tabla-scroll"><table><tr><th>Vence</th><th>LECAP</th><th class="n">Tasa por mes</th><th>CER</th><th class="n">Tasa real por mes</th><th class="n">Inflación implícita</th></tr>
      ${r.breakeven.map((p) => `<tr><td>${esc(fecha(p.vence))}</td><td>${esc(p.lecap)}</td><td class="n">${num(p.tem_lecap, 2)}%</td><td>${esc(p.cer)}</td><td class="n">${num(p.tem_real_cer, 2)}%</td><td class="n"><b>${num(p.inflacion_implicita_mensual, 2)}%</b></td></tr>`).join("")}</table></div>` : ""}
    ${tablaCer(r.tabla_cer)}
    <p class="tenue">Fuentes públicas y gratis: BCRA (dólar mayorista, CER, inflación, tasas), A3 Mercados (dólar futuro), BYMA y data912 (bonos). Se actualiza al cierre de cada día. Solo información: no vota.</p></details>${seisPasos(r.seis_pasos)}`;
}

// 01/12: revisión de la mañana (8:15): qué conviene con cada papel, con el debate alcista/bajista y el último balance
function pintarManana() {
  const r = ESTADO.manana, el = $("#revision-manana");
  if (!el) return;
  if (!r || !(r.papeles || []).length || r.fecha !== HOY()) { el.innerHTML = ""; return; }
  const PESA = { alcista: ["verde", "pesa lo alcista"], bajista: ["rojo", "pesa lo bajista"], parejo: ["amar", "parejo"] };
  const BAL = { bueno: "verde", malo: "rojo", mixto: "amar" };
  const papel = (p) => {
    const d = p.debate, pe = d && PESA[d.pesa];
    const chips = (pe ? `<span class="chip ${pe[0]}">⚖️ ${pe[1]}</span> ` : "") + (BAL[p.balance_veredicto] ? `<span class="chip ${BAL[p.balance_veredicto]}">📊 balance ${p.balance_veredicto === "malo" ? "flojo" : esc(p.balance_veredicto)}</span>` : "")
      + (p.buffett ? ` <span class="chip ${p.buffett_foso ? "verde" : "amar"}">🎩 ${p.buffett_foso ? "con foso" : "sin foso claro"}</span>` : "");
    if (!d && !p.balance && !p.buffett && !p.exigido && !p.beta) return `<p style="margin:4px 0">${esc(p.linea)}</p>`;
    return `<details style="margin:4px 0"><summary>${esc(p.linea)} ${chips}</summary>
      ${d ? `<div class="agente"><b>🐂 Alcista</b><span>${esc(d.alcista)}</span></div><div class="agente"><b>🐻 Bajista</b><span>${esc(d.bajista)}</span></div>
        <p class="tenue">⚖️ ${esc(pe ? pe[1] : "")}${d.por_que ? ": " + esc(d.por_que) : ""}</p>` : ""}
      ${p.balance ? `<div class="agente"><b>📊 Balances</b><span>${esc(p.balance)}</span></div>` : ""}
      ${p.buffett ? `<div class="agente"><b>🎩 Buffett</b><span>${esc(p.buffett)}</span></div>` : ""}
      ${p.exigido ? `<div class="agente"><b>🧮 Precio</b><span>${esc(p.exigido)}</span></div>` : ""}
      ${p.beta ? `<div class="agente"><b>📐 Riesgo</b><span>${esc(p.beta)}</span></div>` : ""}</details>`;
  };
  const car = r.papeles.filter((p) => p.de === "cartera"), lis = r.papeles.filter((p) => p.de === "lista");
  el.innerHTML = `<details class="card eco"><summary><div class="fila"><b>🌅 Revisión de la mañana</b><span class="tenue">${esc(r.hora || "")}</span></div><span class="tenue">${esc(r.corto)}</span></summary>
    ${r.beta?.linea ? `<p style="margin:4px 0 8px">${esc(r.beta.linea)} <span class="tenue">Cierres al ${esc(fecha(r.beta.al))}. Es una tendencia, no un pronóstico; no incluye el dólar CCL. Solo informa.</span></p>` : ""}
    ${(r.tope_anual?.lineas || []).length ? `<div style="margin:4px 0 8px">${r.tope_anual.lineas.map((l) => `<p style="margin:2px 0">${esc(l)}</p>`).join("")}<p class="tenue" style="margin:2px 0">Sale de tu cartera y tus ventas anotadas, con comisión. No cuenta dividendos, rentas ni lo que gana o pierde la plata sin invertir. Solo informa.</p></div>` : ""}
    ${(r.riesgo_abierto?.lineas || []).length ? `<div style="margin:4px 0 8px">${r.riesgo_abierto.lineas.map((l) => `<p style="margin:2px 0">${esc(l)}</p>`).join("")}<p class="tenue" style="margin:2px 0">Con los últimos precios, descontando la comisión de vender. Si el mercado abre con un salto, se puede vender por debajo de la alarma y perder más. Solo informa.</p></div>` : ""}
    ${car.map(papel).join("")}
    ${lis.length ? `<p style="margin:10px 0 4px"><b>Tu lista para entrar</b></p>${lis.map(papel).join("")}` : ""}
    <p class="tenue" style="margin-top:8px">Tocá cada papel para ver el debate (🐂 alcista contra 🐻 bajista), su último balance (ganancia contra lo que esperaban los analistas, ventas y márgenes) y lo que diría 🎩 Buffett (ventaja duradera y precio, en CEDEARs). Es lectura: las posiciones a meses se venden solo por alarma, objetivo, plazo o un hecho relevante.</p></details>`;
}

// 14/11: informe de la semana (se arma el viernes después de reentrenar a los analistas)
function pintarInforme() {
  const r = ESTADO.informe, el = $("#informe-semana");
  if (!el) return;
  if (!r || !(r.secciones || []).length) { el.innerHTML = ""; return; }
  const dias = (new Date(HOY()) - new Date(r.fecha)) / 86400000;
  el.innerHTML = `<details class="card eco" ${dias <= 3 ? "open" : ""}><summary><div class="fila"><b>📰 ${esc(r.titulo)}</b></div><span class="tenue">${esc(r.resumen)}</span></summary>
    ${r.secciones.map((x) => `<p style="margin:10px 0 4px"><b>${esc(x.titulo)}</b></p>${x.lineas.map((l) => `<p style="margin:2px 0">${esc(l)}</p>`).join("")}`).join("")}
    <p class="tenue" style="margin-top:8px">Se arma el último día hábil de cada semana, después de que los analistas se reentrenan con la historia.</p></details>`;
}

function pintarWallStreet() {
  const r = ESTADO.estado?.wallstreet;
  if (!r || !r.clase?.length) { $("#wallstreet").innerHTML = ""; return; }
  const col = r.riesgo >= 0.5 ? "verde" : r.riesgo <= -0.4 ? "rojo" : "amar";
  $("#wallstreet").innerHTML = `<div class="card eco"><div class="fila"><b>🗽 La clase de Wall Street (CEDEARs)</b><span class="chip ${col}">${esc(r.titulo)}</span></div>
    ${r.clase.map((x) => `<p>${esc(x)}</p>`).join("")}
    ${(r.ensena || []).length ? `<p class="tenue"><b>Lo que les enseña hoy al resto:</b></p>${r.ensena.map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}` : ""}
    <p class="tenue">Opina en los CEDEARs con tendencia (promedio de 200 ruedas) y momentum de 12 meses en dólares. ${r.ensenanza_activa ? esc(r.ensenanza_motivo) : "⏸ " + esc(r.ensenanza_motivo || "")}</p>
    <p class="tenue">Datos de Wall Street al cierre del ${esc(fecha(r.fecha))}.</p></div>`;
}

function pintarCripto() {
  const r = ESTADO.estado?.cripto;
  if (!r || !r.clase?.length) { $("#cripto").innerHTML = ""; return; }
  const est = r.btc?.estado, col = est === "alcista" ? "verde" : est === "bajista" ? "rojo" : "amar";
  $("#cripto").innerHTML = `<div class="card eco"><div class="fila"><b>₿ La visión Cripto</b><span class="chip ${col}">${esc(r.titulo)}</span></div>
    ${r.clase.map((x) => `<p>${esc(x)}</p>`).join("")}
    ${(r.ensena || []).map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}
    <p class="tenue">Agente a prueba: si con los datos no demuestra que aporta, se discontinúa.</p></div>`;
}

const NOMBRE_GRUPO = { soberanos: "Bonos soberanos", ons: "ONs", letras: "Letras", bonos: "Bonos" };
function pintarMAE() {
  const r = ESTADO.estado?.mae, dias = ESTADO.estado?.mae_dias || [];
  if (!r && !dias.length) { $("#mae").innerHTML = ""; return; }
  const res = r?.resumen || {};
  const tablaRes = Object.keys(res).length ? `<div class="tabla-scroll"><table><tr><th>Ahora</th><th class="n">Diferencia típica</th><th class="n">9 de cada 10, menos de</th><th class="n">Más de 1%</th><th class="n">Papeles</th></tr>
    ${Object.entries(res).map(([g, x]) => `<tr><td>${esc(NOMBRE_GRUPO[g] || g)}</td><td class="n">${num(x.mediana, 2)}%</td><td class="n">${num(x.p90, 2)}%</td><td class="n">${x.mayor_1pct}</td><td class="n">${x.n}</td></tr>`).join("")}</table></div>` : "";
  const pares = (r?.pares || []).filter((p) => Math.abs(p.dif) >= 0.5).slice(0, 10);
  const tablaPares = pares.length ? `<p class="tenue" style="margin-top:10px"><b>Mayores diferencias</b> (con volumen en los dos mercados). Negativo = más barato en MAE.</p>
    <div class="tabla-scroll"><table><tr><th>Papel</th><th class="n">MAE</th><th class="n">BYMA</th><th class="n">Diferencia</th></tr>
    ${pares.map((p) => `<tr><td><span class="link" data-abrir-debate="${esc(p.ticker)}">${esc(p.ticker)}</span> <span class="tenue">${esc(p.plazo_mae)}</span></td><td class="n">${num(p.mae, 2)}</td><td class="n">${num(p.byma, 2)}</td>
      <td class="n" style="color:var(--${p.dif < 0 ? "verde" : "rojo"})"><b>${pct(p.dif, 2)}</b></td></tr>`).join("")}</table></div>` : '<p class="tenue">Ahora no hay diferencias de 0,5% o más con volumen en los dos mercados.</p>';
  const hist = dias.length ? `<p class="tenue" style="margin-top:10px"><b>Al cierre de cada día</b> (diferencia típica): ${dias.slice(-10).reverse().map((d) =>
    `${esc(fecha(d.fecha))}: ${Object.entries(d.resumen).map(([g, x]) => `${esc(NOMBRE_GRUPO[g] || g)} ${num(x.mediana, 2)}%`).join(", ")}`).join(" · ")}</p>` : "";
  $("#mae").innerHTML = `<div class="card eco"><div class="fila"><b>⚖️ MAE contra BYMA</b><span class="tenue">${esc(r?.hora || "")}</span></div>
    <p class="tenue">El mismo bono o la misma ON cotiza en los dos mercados. Si la diferencia es grande y hay volumen, el radar avisa: conviene comprar donde está más barato (o es un precio viejo: mirar las puntas).</p>
    ${tablaRes}${tablaPares}${hist}</div>`;
}

function pintarGanadores() {
  const r = ESTADO.estado?.ganadores, box = $("#ganadores");
  if (!box) return;
  if (!r || (!(r.lista || []).length && !Object.keys(r.prueba || {}).length)) { box.innerHTML = ""; return; }
  const pr = Object.entries(r.prueba || {});
  const NOM = { tendencia: "Plantilla de tendencia", maximo_52: "Máximo de 52 semanas", gap: "Gap con volumen", contraccion: "Contracción de volatilidad" };
  const tabla = pr.length ? `<div class="tabla-scroll"><table><tr><th>Estrategia</th><th class="n">Plazo</th><th class="n">Acierta</th><th class="n">Le gana al promedio</th><th class="n">Casos</th></tr>
    ${pr.map(([k, x]) => `<tr><td>${esc(x.nombre || k)}${x.activa ? " ✅" : ""}</td><td class="n">${x.plazo || "—"} r.</td><td class="n">${x.acierto != null ? num(x.acierto, 0) + "%" : "—"}</td>
      <td class="n" style="color:var(--${(x.exceso || 0) > 0 ? "verde" : "rojo"})">${x.exceso != null ? pct(x.exceso, 1) : "—"}</td><td class="n">${x.casos || "—"}</td></tr>`).join("")}</table></div>` : "";
  const act = new Set(pr.filter(([, x]) => x.activa).map(([k]) => k));
  const lista = (r.lista || []).slice(0, 10).map((x) => `<div class="agente"><b>${estrella(x.ticker, "Cazador")}<span class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</span><br><span class="tenue">RS ${x.rs}</span></b>
    <span>${Object.entries(x.estrategias).map(([k, t]) => `<span class="chip ${act.has(k) ? "verde" : ""}">${esc(NOM[k] || k)}</span> ${esc(t)}`).join("<br>")}</span></div>`).join("");
  box.innerHTML = `<div class="card eco"><div class="fila"><b>🏆 Cazador de ganadores</b><span class="tenue">lista del ${esc(fecha(r.fecha || ""))}</span></div>
    <p class="tenue">Las herramientas de los profesionales de Wall Street (Minervini, CAN SLIM, máximos de 52 semanas, deriva post-resultados) aplicadas a los CEDEARs y probadas con 5 años. En verde, las que le ganaron al promedio: solo esas votan.</p>
    ${tabla}${lista ? `<p style="margin-top:10px"><b>Hoy cumplen alguna</b></p>${lista}` : ""}</div>`;
}

const NOMBRE_REGLA_MIN = { acumula: "Acumula reservas", pierde: "Pierde reservas", tasa_real_alta: "Tasa real alta", tasa_real_negativa: "Tasa real negativa",
  inflacion_baja: "Inflación bajando", dolar_acelera: "Dólar acelerando", pago_cerca_con_reservas: "Pago de deuda cerca, con reservas" };

// ---------- 🗳️ el Comité: quién votó qué y con cuánto peso ----------
function pintarComite() {
  const box = $("#comite"); if (!box) return;
  const c = ESTADO.estado?.comite || {};
  const hoyActa = c.fecha === HOY() ? c.acta || [] : [];
  const hist = Object.entries(c.historial || {}).filter(([f]) => f !== HOY()).sort((a, b) => b[0].localeCompare(a[0]));
  if (!hoyActa.length && !hist.length) { box.innerHTML = ""; return; }
  const x = (p) => "x" + num(p, 1);
  const fila = (a) => `<div class="rg-fila"><span class="rg-n" style="${a.aprobada ? "" : "background:var(--borde);color:var(--tenue)"}">${a.aprobada ? "✔" : "✕"}</span><div>
    ${estrella(a.ticker, "Comité")}<b class="link" data-abrir-debate="${esc(a.ticker)}">${esc(a.ticker)}</b>
    <span class="tenue">· a favor ${num(a.favor, 1)} · en contra ${num(a.contra, 1)}${a.ruedas ? ` · plazo ${a.ruedas} ruedas` : ""}</span>
    <div class="tiras" style="margin-top:4px">${(a.votos || []).map((v) => `<span class="chip chico2 ${v.voto > 0 ? "verde" : "rojo"}" style="${v.cuenta === false ? "opacity:.5" : ""}" title="${esc(v.cuenta === false ? `No suma: mira lo mismo que ${v.misma_familia || "otro analista"}. ` : "")}${esc(v.texto || "")}">${v.voto > 0 ? "▲" : "▼"} ${esc(v.nombre)} ${x(v.peso)}${v.cuenta === false ? " (repite)" : ""}</span>`).join("")}</div>
    ${a.aprobada ? "" : `<div class="tenue" style="font-size:13px;margin-top:2px">${esc(a.motivo || "")}</div>`}</div></div>`;
  // 13/11: arriba solo lo que pasó TODO (votos + revisión en frío del precio de entrada). Lo demás, plegado y con el motivo.
  const bloque = (acta) => { const ok = acta.filter((a) => a.aprobada && a.propuesta), frio = acta.filter((a) => a.aprobada && !a.propuesta), no = acta.filter((a) => !a.aprobada);
    const filaFrio = (a) => fila(a).replace(/<\/div><\/div>$/, `<div class="tenue" style="font-size:13px;margin-top:2px">❌ ${a.frio ? "Revisión en frío: " + esc(a.frio) + (a.frio_motivo ? " — " + esc(a.frio_motivo) : "") : "No llegó a revisarse: el cupo del día ya estaba cubierto"}</div></div></div>`);
    return (ok.length ? ok.map(fila).join("") : '<p><b>Ninguna para comprar hoy.</b> <span class="tenue">Ninguna pasó la revisión del precio de entrada.</span></p>')
      + (frio.length ? `<details><summary>Votadas a favor pero descartadas por el precio de entrada · ${frio.length}</summary>${frio.map(filaFrio).join("")}</details>` : "")
      + (no.length ? `<details><summary>Filtradas en la votación · ${no.length}</summary>${no.map(fila).join("")}</details>` : ""); };
  const pes = Object.entries(c.pesos || {}).sort((a, b) => b[1].peso - a[1].peso);
  box.innerHTML = `<h2>🗳️ Comité <span class="hora">· ${esc(c.hora || "")}</span></h2><div class="card">
    <p class="tenue" style="margin-top:0">Arriba solo aparecen las que pasaron TODO: la votación (2 o más a favor y al menos 1,6 veces más peso a favor) y la revisión en frío del precio de entrada. Cada voto pesa según cuánto acertó de verdad.</p>
    ${hoyActa.length ? bloque(hoyActa) : '<p class="tenue">Hoy todavía no votó nada.</p>'}
    ${hist.length ? `<details><summary>Días anteriores</summary>${hist.map(([f, acta]) => `<details class="dia-pron"><summary><b>${esc(tituloDia(f))}</b> <span class="tenue">· ${acta.filter((a) => a.aprobada && a.propuesta).length} para comprar · ${acta.filter((a) => !(a.aprobada && a.propuesta)).length} descartadas</span></summary>${bloque(acta)}</details>`).join("")}</details>` : ""}
    ${pes.length ? `<details><summary>Peso de cada analista hoy</summary>${pes.map(([k, p]) => `<div class="evento"><span class="ev-ic">⚖️</span><span><b>${esc(nombreAg(k))}</b> ${x(p.peso)} <span class="tenue">· acertó ${p.acierto}% de ${p.casos} (${esc(p.fuente)})</span></span></div>`).join("")}</details>` : ""}</div>`;
}

// ---------- herramientas profesionales: analistas, insiders, sectores ----------
function pintarProfesionales() {
  const r = ESTADO.estado?.profesionales, box = $("#profesionales");
  if (!box) return;
  if (!r || (!Object.keys(r.lista || {}).length && !Object.keys(r.prueba || {}).length)) { box.innerHTML = ""; return; }
  const pr = Object.entries(r.prueba || {}), act = new Set(pr.filter(([, x]) => x.activa).map(([k]) => k));
  const NOM = { analistas: "📈 Analistas mejoran", insiders: "🧑‍💼 Compran los de adentro", sector: "🔄 Sector líder" };
  const tabla = pr.length ? `<div class="tabla-scroll"><table><tr><th>Herramienta</th><th class="n">Plazo</th><th class="n">Acierta</th><th class="n">Le gana al promedio</th><th class="n">Casos</th></tr>
    ${pr.map(([k, x]) => `<tr><td>${esc(NOM[k] || x.nombre || k)}${x.activa ? " ✅" : ""}</td><td class="n">${x.plazo || "—"} r.</td><td class="n">${x.acierto != null ? num(x.acierto, 0) + "%" : "—"}</td>
      <td class="n" style="color:var(--${(x.exceso || 0) > 0 ? "verde" : "rojo"})">${x.exceso != null ? pct(x.exceso, 1) : "—"}</td><td class="n">${x.casos || "—"}</td></tr>`).join("")}</table></div>` : "";
  const sec = Object.entries(r.sectores_3m || {});
  const sectores = sec.length ? `<p style="margin-top:10px"><b>Rotación sectorial</b> <span class="tenue">· suba de los últimos 3 meses en EE.UU.</span></p><div class="tiras" style="margin-top:4px">
    ${sec.map(([e, v]) => `<span class="chip ${(r.lideres || []).includes(e) ? "verde" : v < 0 ? "rojo" : ""}">${esc((r.nombres || {})[e] || e)} ${pct(v, 0)}</span>`).join("")}</div>` : "";
  const filas = Object.entries(r.lista || {}).map(([tk, ev]) => [tk, ev, Object.keys(ev).filter((k) => k !== "sector" || Object.keys(ev).length > 1 || act.has("sector"))])
    .filter(([, , ks]) => ks.length).sort((a, b) => b[2].length - a[2].length || (b[1].insiders ? 1 : 0) - (a[1].insiders ? 1 : 0)).slice(0, 15);
  const lista = filas.map(([tk, ev]) => `<div class="agente"><b>${estrella(tk, "Wall Street")}<span class="link" data-abrir-debate="${esc(tk)}">${esc(tk)}</span></b>
    <span>${Object.entries(ev).map(([k, t]) => `<span class="chip ${act.has(k) ? "verde" : ""}">${esc(NOM[k] || k)}</span> ${esc(t)}`).join("<br>")}</span></div>`).join("");
  box.innerHTML = `<div class="card eco"><div class="fila"><b>🏛️ Herramientas de Wall Street</b><span class="tenue">lista del ${esc(fecha(r.fecha || ""))}</span></div>
    <p class="tenue">Lo que miran los fondos grandes: si los analistas de los bancos mejoran su opinión, si los directivos compran acciones con su plata y qué sectores lideran. Cada una probada contra el promedio de los CEDEARs; en verde las que ganaron (solo esas votan). Las compras de directivos se muestran, pero nunca votan: con 20 años de historia no pagan la comisión.</p>
    ${tabla}${sectores}${lista ? `<p style="margin-top:10px"><b>Hoy marcan</b></p>${lista}` : ""}</div>`;
}

// ---------- 🎯 radar de ganadores: todo lo que marcan las herramientas, junto ----------
function radarGanadores() {
  const e = ESTADO.estado || {}, m = new Map();
  const add = (tk, her, txt, prueba) => { if (!tk) return; const x = m.get(tk) || { ticker: tk, h: [], n: 0, probadas: 0 };
    if (x.h.some((y) => y.her === her)) return; x.h.push({ her, txt, prueba }); x.n++; if (prueba) x.probadas++; m.set(tk, x); };
  const pg = e.ganadores?.prueba || {};
  const NOMG = { tendencia: "Tendencia", maximo_52: "Máximo 52 sem.", gap: "Gap con volumen", contraccion: "Contracción" };
  (e.ganadores?.lista || []).forEach((x) => Object.keys(x.estrategias || {}).forEach((k) => add(x.ticker, "🏆 " + (NOMG[k] || k), x.estrategias[k], pg[k]?.activa)));
  const pp = e.profesionales?.prueba || {};
  const NOMP = { analistas: "📈 Analistas", insiders: "🧑‍💼 Insiders", sector: "🔄 Sector líder" };
  Object.entries(e.profesionales?.lista || {}).forEach(([tk, ev]) => Object.entries(ev).forEach(([k, t]) => { if (k !== "sector") add(tk, NOMP[k] || k, t, pp[k]?.activa); }));
  (e.anticipos || []).filter((a) => a.atraso > 0.5).forEach((a) => add(a.ticker, "⏩ Anticipo NY", `en NY ${num(a.us, 1)}%, le falta ${num(a.atraso, 1)}%`, true));
  (e.anticipo_lista?.lista || []).forEach((x) => add(x.ticker, "⏩ Anticipador", (x.razones || []).join(" · "), e.anticipo_lista?.activo));
  (e.mundo?.empresas || []).filter((x) => x.dir > 0).forEach((x) => add(x.ticker, "🌍 Corresponsal", ((x.titulares || [])[0] || {}).titulo || "", true));
  Object.values(e.oportunidades || {}).flat().forEach((o) => add(o.ticker, "✅ Oportunidad de la mesa", o.resumen_jefe || "", true));
  // el sector líder suma como confirmación (sola marcaría a medio Nasdaq)
  Object.entries(e.profesionales?.lista || {}).forEach(([tk, ev]) => { if (ev.sector && m.has(tk)) add(tk, NOMP.sector, ev.sector, pp.sector?.activa); });
  return [...m.values()].sort((a, b) => b.n - a.n || b.probadas - a.probadas);
}
function pintarRadarGanadores() {
  const box = $("#radar-ganadores"); if (!box) return;
  const xs = radarGanadores();
  if (!xs.length) { box.innerHTML = ""; return; }
  const enCartera = new Set((USUARIO.cartera || []).map((c) => String(c.ticker).toUpperCase()));
  const fila = (x) => `<div class="rg-fila"><span class="rg-n" title="herramientas que lo marcan">${x.n}</span><div>
    ${estrella(x.ticker, "Radar de ganadores")}<b class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</b>${enCartera.has(x.ticker) ? ' <span class="chip chico2">en tu cartera</span>' : ""}
    <div class="tiras" style="margin-top:4px">${x.h.map((h) => `<span class="chip chico2 ${h.prueba ? "verde" : ""}" title="${esc(h.txt || "")}">${esc(h.her)}</span>`).join("")}</div></div></div>`;
  const top = xs.slice(0, 8), resto = xs.slice(8, 40);
  box.innerHTML = `<h2>🎯 Radar de ganadores <span class="tenue">· ${xs.length} papeles</span></h2><div class="card">
    <p class="tenue" style="margin-top:0">Todo lo que marcan las herramientas para anticipar ganadores, en un solo lugar. El número es cuántas lo marcan a la vez (más es mejor); en verde, las que ya demostraron ganarle al promedio. Tocá ☆ para seguirlo o el nombre para ver el debate.</p>
    ${top.map(fila).join("")}
    ${resto.length ? `<details><summary>Ver ${resto.length} más</summary>${resto.map(fila).join("")}</details>` : ""}
    <p class="tenue" style="margin-bottom:0"><button class="chico" data-ir="mercado|#ganadores">Detalle de cada herramienta ›</button></p></div>`;
}

// ---------- grupos de Mercado ----------
let GRUPO_M = "todo";
try { GRUPO_M = localStorage.getItem("mesa_grupo_m") || "todo"; } catch (_) {}
function verGrupoMercado(g) {
  GRUPO_M = g; try { localStorage.setItem("mesa_grupo_m", g); } catch (_) {}
  document.querySelectorAll("#m-grupos [data-gm]").forEach((b) => b.classList.toggle("prim", b.dataset.gm === g));
  document.querySelectorAll(".m-grupo").forEach((d) => d.classList.toggle("oculto", g !== "todo" && d.dataset.g !== g));
}
document.querySelectorAll("#m-grupos [data-gm]").forEach((b) => b.addEventListener("click", () => verGrupoMercado(b.dataset.gm)));
verGrupoMercado(GRUPO_M);

// ---------- dólar MEP más barato (18/12): comprar un papel en pesos y venderlo en dólares ----------
const TIPO_MEP = { bono: "Bono", on: "ON", cedear: "CEDEAR" };
function pintarDolarMep() {
  const r = ESTADO.estado?.dolar_mep, box = $("#dolar-mep");
  if (!box) return;
  if (!r) { box.innerHTML = ""; return; }
  const filas = r.filas || [];
  if (!filas.length) {
    box.innerHTML = '<div class="card"><div class="fila"><b>💵 Dólar MEP más barato</b></div><p class="tenue">En esta ronda no hay papeles con las dos líneas (pesos y dólares) operando para calcularlo.</p></div>';
    return;
  }
  const m = filas[0], monto = r.ejemplo_ars || 1000000, n0 = (x) => num(x, 0);
  const fila = (f) => `<tr><td class="n">${f.puesto}</td><td><b class="link" data-abrir-debate="${esc(f.ticker)}">${esc(f.ticker)}</b> <span class="tenue">${esc(TIPO_MEP[f.tipo] || f.tipo)}</span>${f.con_puntas ? "" : ' <span class="chip amar" title="Sin puntas: calculado con el último precio">aprox.</span>'}</td>
    <td class="n"><b>$${num(f.tc_neto)}</b></td><td class="n">${f.vs_mejor_pct ? "+" + num(f.vs_mejor_pct) + "%" : "el mejor"}</td><td class="n">US$ ${num(f.ejemplo?.dolares)}</td></tr>`;
  const det = (f) => `<p class="tenue">• <b>${esc(f.ticker)}</b>: comprás ${n0(f.ejemplo?.nominales)} ${f.tipo === "cedear" ? "CEDEARs" : "nominales"} de ${esc(f.ticker)} a $${num(f.precio_ars)}${f.factor === 100 ? " (cada 100)" : ""} y vendés ${esc(f.ticker_usd)} a US$ ${num(f.precio_usd)}${f.factor === 100 ? " (cada 100)" : ""}: gastás $${n0(f.ejemplo?.pesos)} y te quedan US$ ${num(f.ejemplo?.dolares_enteros ?? f.ejemplo?.dolares)}${f.ejemplo?.sobra_ars >= 1 ? ` (te sobran $${n0(f.ejemplo.sobra_ars)} porque se compran ${f.tipo === "cedear" ? "CEDEARs" : "nominales"} enteros)` : ""}.${f.punta_usd ? ` La punta compradora en dólares toma hasta US$ ${n0(f.punta_usd)}.` : ""}</p>`;
  const ref = r.mep_al30 ? ` El MEP de referencia (AL30, sin comisiones) está en $${num(r.mep_al30)}.` : "";
  const h = r.historia, colH = h ? ({ caro: "rojo", barato: "verde" }[h.estado] || "") : "";
  const hist = h ? `<p>${h.estado === "caro" || h.estado === "barato" ? `<span class="chip ${colH}">MEP ${h.estado}</span> ` : ""}<b>¿Está caro o barato?</b> ${esc(h.texto)}${h.canje_texto ? ` ${esc(h.canje_texto)}` : ""} <span class="link tenue" data-ir="mercado|#ratios">Ver ratios ›</span></p>` : "";
  box.innerHTML = `<div class="card"><div class="fila"><b>💵 Dólar MEP más barato</b><span class="tenue">de más barato a más caro</span></div>
    <p class="tenue">Para comprar dólares comprás un papel en pesos y vendés el mismo papel en dólares (la línea que termina en D). Cada papel deja un dólar distinto. Precio de compra = punta vendedora en pesos, precio de venta = punta compradora en dólares, con ${num(r.comision_pct, 1)}% de comisión en cada punta.${ref}</p>
    ${hist}<p><b>Hoy conviene ${esc(m.ticker)}</b> (${esc(TIPO_MEP[m.tipo] || m.tipo)}): el dólar te sale <b>$${num(m.tc_neto)}</b>. Con $${n0(monto)} te quedan <b>US$ ${num(m.ejemplo?.dolares)}</b>.</p>
    <div class="tabla-scroll"><table><tr><th class="n">#</th><th>Papel</th><th class="n">Dólar</th><th class="n">vs. el mejor</th><th class="n">Con $${n0(monto)} te quedan</th></tr>${filas.map(fila).join("")}</table></div>
    <details><summary>Ver el ejemplo paso a paso</summary>${filas.map(det).join("")}
      <p class="tenue">Desde 2025 no hace falta esperar (parking) entre la compra en pesos y la venta en dólares para personas. Los dólares quedan en tu cuenta del bróker (MEP). Los precios son de la ronda de las ${esc(ESTADO.estado?.hora || "")}: confirmá las puntas antes de operar.</p></details></div>`;
}

// ---------- ratios entre pares con bandas (21/12, idea del Monitor de Ratios de Matriz) ----------
let GRUPO_RATIO = "acciones";
const COLOR_RATIO = { caro: "rojo", barato: "verde" };
const decRatio = (x) => (x != null && Math.abs(x) >= 100 ? 2 : 4);
function graficoRatio(g) {
  if (!g || g.length < 2) return "";
  const W = 320, H = 90, vals = g.flatMap((x) => [x[1], x[3], x[4]]), lo = Math.min(...vals), hi = Math.max(...vals), rg = hi - lo || 1;
  const X = (i) => (i / (g.length - 1)) * (W - 4) + 2, Y = (v) => H - 4 - ((v - lo) / rg) * (H - 8);
  const linea = (k) => g.map((x, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(x[k]).toFixed(1)}`).join("");
  const banda = linea(3) + g.slice().reverse().map((x, j) => `L${X(g.length - 1 - j).toFixed(1)},${Y(x[4]).toFixed(1)}`).join("") + "Z";
  const u = g[g.length - 1];
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:420px;height:auto" role="img" aria-label="Ratio y bandas">
    <path d="${banda}" fill="currentColor" opacity="0.08"/><path d="${linea(2)}" fill="none" stroke="currentColor" stroke-dasharray="3 3" opacity="0.5"/>
    <path d="${linea(1)}" fill="none" stroke="#3b82f6" stroke-width="1.6"/><circle cx="${X(g.length - 1)}" cy="${Y(u[1])}" r="3" fill="#3b82f6"/></svg>
    <p class="tenue" style="margin:0">${esc(/^\d{4}-/.test(g[0][0]) ? fecha(g[0][0]) : g[0][0])} → hoy · línea azul = ratio, punteada = media, sombra = banda</p>`;
}
function barraRatio(z) {
  if (z === null || z === undefined) return "";
  const p = Math.max(0, Math.min(100, 50 + (z / 3) * 50));
  return `<span title="La raya negra dentro de la zona clara = adentro de la banda" style="display:inline-block;position:relative;width:80px;height:8px;border-radius:4px;background:linear-gradient(90deg,var(--verde) 0 16%,transparent 16% 84%,var(--rojo) 84%);vertical-align:middle;outline:1px solid #8884">
    <span style="position:absolute;left:calc(${p}% - 2px);top:-3px;width:4px;height:14px;background:currentColor;border-radius:2px"></span></span>`;
}
function pintarRatios() {
  const r = ESTADO.estado?.ratios, box = $("#ratios");
  if (!box) return;
  if (!r || !r.grupos) { box.innerHTML = ""; return; }
  const grupos = Object.keys(r.grupos);
  if (!grupos.includes(GRUPO_RATIO)) GRUPO_RATIO = grupos[0];
  const filas = r.grupos[GRUPO_RATIO] || [];
  const fila = (f) => {
    const pr = f.prueba || {}, d = decRatio(f.media ?? f.ratio);
    const chip = f.estado === "caro" || f.estado === "barato" ? `<span class="chip ${COLOR_RATIO[f.estado]}">${esc(f.a)} ${f.estado}</span>` : f.estado === "sin_datos" ? '<span class="chip">sin historia</span>' : "";
    return `<details><summary><b>${esc(f.id)}</b> <span class="tenue">${esc(f.nombre || "")}</span> ${chip}
      <span style="float:right">${f.ratio != null ? num(f.ratio, d) : "—"} ${barraRatio(f.z)}</span></summary>
      <p>${esc(f.texto)}</p>
      ${f.media != null ? `<div class="grilla"><div class="met"><span>Media ${r.ventana} ruedas</span><b>${num(f.media, d)}</b></div>
        <div class="met"><span>Banda</span><b>${num(f.banda_inf, d)} a ${num(f.banda_sup, d)}</b></div>
        <div class="met"><span>Contra la media</span><b>${pct(f.vs_media_pct, 1)}</b></div><div class="met"><span>Percentil del año</span><b>${f.percentil_anio ?? "—"}</b></div></div>
        ${graficoRatio(f.grafico)}
        ${pr.casos ? `<p class="tenue">Prueba con la historia (${f.ruedas} ruedas): salió de la banda ${pr.casos} veces y en ${pr.volvio} (${pr.pct}%) volvió a la media en menos de ${pr.plazo} ruedas${pr.ruedas_mediana ? ` (la mitad, en ${num(pr.ruedas_mediana, 0)} ruedas o menos)` : ""}.</p>` : ""}`
        : `<p class="tenue">Faltan ruedas con los dos papeles (hay ${f.ruedas}; hacen falta ${r.ventana}). El cierre de la tarde les carga la historia.</p>`}
      ${f.grupo !== "dolar" ? `<p><span class="link" data-abrir-debate="${esc(f.a)}">Debate ${esc(f.a)} ›</span> · <span class="link" data-abrir-debate="${esc(f.b)}">Debate ${esc(f.b)} ›</span></p>` : ""}</details>`;
  };
  const ext = (r.extremos || []).length;
  box.innerHTML = `<div class="card"><div class="fila"><b>⚖️ Ratios entre pares</b><span class="tenue">${ext ? `${ext} fuera de la banda` : "todos adentro de su banda"}</span></div>
    <p class="tenue">Precio de un papel dividido el de otro parecido. Si el ratio pasa la banda de arriba (media de ${r.ventana} ruedas ± ${num(r.desvios, 0)} desvíos), el primero está caro contra el segundo y conviene mirar rotar; si pasa la de abajo, al revés. Es un dato para los analistas: no vota ni propone solo.</p>
    <div class="tiras">${grupos.map((g) => `<button class="chico${g === GRUPO_RATIO ? " prim" : ""}" data-gr="${esc(g)}">${esc((r.nombres || {})[g] || g)}</button>`).join("")}</div>
    ${filas.length ? filas.map(fila).join("") : '<p class="tenue">Sin pares en este grupo.</p>'}</div>`;
  box.querySelectorAll("[data-gr]").forEach((b) => b.addEventListener("click", () => { GRUPO_RATIO = b.dataset.gr; pintarRatios(); }));
}

function pintarMinistro() {
  const r = ESTADO.estado?.ministro, box = $("#ministro");
  if (!box) return;
  if (!r) { box.innerHTML = ""; return; }
  const f = r.foto || {}, n0 = (v, d = 0) => (v == null ? "—" : num(v, d));
  const ind = [["Reservas BCRA", `US$ ${n0(f.reservas)} M`, f.reservas_20d != null ? `${f.reservas_20d >= 0 ? "+" : ""}${n0(f.reservas_20d)} M en 20 ruedas` : ""],
    ["Compras del BCRA", f.compras_20d != null ? `US$ ${n0(f.compras_20d)} M` : "—", "últimas 20 ruedas"],
    ["Tasa real", f.tasa_real != null ? `${num(f.tasa_real, 1)} pp` : "—", f.tamar ? `TAMAR ${num(f.tamar, 1)}% − inflación esperada ${num(f.expectativa, 1)}%` : ""],
    ["Inflación", f.inflacion != null ? `${num(f.inflacion, 1)}% mensual` : "—", f.inflacion_tendencia != null ? (f.inflacion_tendencia < 0 ? "bajando" : f.inflacion_tendencia > 0 ? "subiendo" : "estable") : ""],
    ["Dólar mayorista", f.tc ? `$${n0(f.tc, 2)}` : "—", f.tc_20d_pct != null ? `${pct(f.tc_20d_pct, 1)} en 20 ruedas` : ""],
    ["Próximo pago de deuda", f.pago_deuda ? fecha(f.pago_deuda) : "—", f.dias_pago_deuda != null ? `faltan ${f.dias_pago_deuda} días` : ""],
    ...(f.rollover != null ? [["Rollover del Tesoro", `${num(f.rollover, 0)}%`, f.rollover < 100 ? "libera pesos al mercado" : "absorbe pesos"]] : [])];
  const reglas = (r.reglas || []).map((x) => `<p>• ${esc(x.texto)} <span class="chip ${x.estado ? "verde" : x.estado === false ? "" : "amar"}">${x.estado ? "probado: vota" : x.estado === false ? "solo dato" : "a prueba"}</span></p>`).join("");
  const pr = Object.entries(r.prueba || {});
  const tabla = pr.length ? `<div class="tabla-scroll"><table><tr><th>Regla</th><th class="n">Acierta</th><th class="n">Prom. 20 ruedas</th><th class="n">Casos</th></tr>
    ${pr.map(([k, x]) => `<tr><td>${esc(NOMBRE_REGLA_MIN[k] || k)}${x.activa ? " ✅" : ""}</td><td class="n">${num(x.acierto, 0)}%</td><td class="n">${pct(x.promedio, 1)}</td><td class="n">${x.casos}</td></tr>`).join("")}</table></div>` : "";
  const tit = (r.titulares || []).slice(0, 4).map((n) => `<div class="evento"><span class="ev-ic">📰</span><span>${n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener">${esc(n.titulo)}</a>` : esc(n.titulo)}</span></div>`).join("");
  box.innerHTML = `<div class="card eco"><div class="fila"><b>🏛️ El Ministro</b><span class="tenue">política económica · BCRA ${esc(fecha(f.fecha || ""))}</span></div>
    <p class="tenue">Mira el mercado como el Ministerio de Economía: reservas, compras del BCRA, tasa real, inflación, dólar y pagos de deuda. Lo que ve lo comparte con toda la mesa.</p>
    <div class="grilla">${ind.map(([t, v, d]) => `<div class="met"><span>${t}</span><b>${v}</b><span>${esc(d)}</span></div>`).join("")}</div>
    ${reglas ? `<p style="margin-top:10px"><b>Lo que hoy le dice a la mesa</b></p>${reglas}` : '<p class="tenue" style="margin-top:10px">Hoy ninguna señal de política económica fuerte.</p>'}
    ${tabla ? `<p class="tenue" style="margin-top:10px"><b>Probado con la historia</b> (cada regla, a 20 ruedas): solo votan las que ganaron más que la comisión.</p>${tabla}` : ""}
    ${(r.cartera || []).length ? `<p style="margin-top:10px"><b>Tu cartera, según el Ministro</b></p>${r.cartera.map((c) => `<p class="tenue">• <b class="link" data-abrir-debate="${esc(c.ticker)}">${esc(c.ticker)}</b>: ${esc(c.texto)}</p>`).join("")}` : ""}
    ${tit ? `<p class="tenue" style="margin-top:10px"><b>Lo último del Ministro</b></p>${tit}` : ""}</div>`;
}

const NOMBRE_TEMA = { empresa_rumor: "Rumores de empresas", empresa_hecho: "Noticias de empresas" };
function pintarMundo() {
  const r = ESTADO.estado?.mundo;
  if (!r) { $("#mundo").innerHTML = ""; return; }
  const link = (n) => n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener">${esc(n.titulo)}</a>` : esc(n.titulo);
  const chips = (ef) => Object.entries(ef).map(([tk, d]) => `<span class="chip ${d > 0 ? "verde" : "rojo"}">${esc(tk)} ${d > 0 ? "▲" : "▼"}</span>`).join(" ");
  const temas = (r.temas || []).map((t) => `<div class="tema-mundo"><b>${esc(t.nombre)}</b> <span class="tenue">· ${t.n} titulares${t.base ? ` (lo normal: ${num(t.base, 0)})` : ""}</span>
    ${t.nuevo === false ? '<span class="chip">tema de fondo: no vota</span>' : '<span class="chip verde">novedad: vota</span>'}
    <p class="tenue">${esc(t.explica)}</p><div class="tiras">${chips(t.efectos)}</div>
    ${t.titulares.slice(0, 3).map((n) => `<div class="evento"><span class="ev-ic">📰</span><span>${link(n)} <span class="tenue">${esc(n.fuente || "")}</span></span></div>`).join("")}</div>`).join("");
  const emp = (r.empresas || []).map((e) => `<div class="evento"><span class="ev-ic">${e.dir > 0 ? "🟢" : "🔴"}</span><span>${estrella(e.ticker, "Corresponsal")}<b class="link" data-abrir-debate="${esc(e.ticker)}">${esc(e.ticker)}</b>
    ${e.rumor ? '<span class="chip">rumor</span> ' : ""}${link(e.titulares[0])}</span></div>`).join("");
  const st = Object.entries(r.stats || {}).filter(([, x]) => x.casos);
  const tablaSt = st.length ? `<p class="tenue" style="margin-top:10px"><b>Cómo le fue</b> (a 5 ruedas, lo que el tema anticipaba): con 10 casos o más, si no acierta se silencia solo.</p>
    <div class="tabla-scroll"><table><tr><th>Tema</th><th class="n">Acierta</th><th class="n">Promedio</th><th class="n">Casos</th></tr>
    ${st.map(([k, x]) => `<tr><td>${esc(NOMBRE_TEMA[k] || k.replaceAll("_", " "))}</td><td class="n">${num(x.aciertos / x.casos * 100, 0)}%</td><td class="n">${pct(x.suma_ret / x.casos, 2)}</td><td class="n">${x.casos}</td></tr>`).join("")}</table></div>`
    : '<p class="tenue" style="margin-top:10px">Agente a prueba: arranca con medio voto. Su estadística propia sale a la semana de las primeras noticias.</p>';
  $("#mundo").innerHTML = `<div class="card eco"><div class="fila"><b>🌍 El Corresponsal</b><span class="tenue">${esc(r.hora || "")} · ${r.titulares || 0} titulares leídos</span></div>
    <p class="tenue">Lee portales y diarios del mundo y de Argentina cada 30 minutos. Si detecta un tema que mueve precios (guerra en el Golfo, la Fed, aranceles, China, Vaca Muerta, el FMI...) o una noticia de una empresa, se lo dice a la mesa y el Jefe lo escucha.</p>
    ${temas || '<p class="tenue">Ahora no hay temas del mundo que muevan precios.</p>'}
    ${emp ? `<p style="margin-top:10px"><b>Empresas</b></p>${emp}` : ""}${tablaSt}</div>`;
}

function pintarADR() {
  const r = ESTADO.estado?.adr;
  if (!r || (!r.filas?.length && !r.vivo?.length)) { $("#adr").innerHTML = ""; return; }
  const color = (v, u = 1) => (Math.abs(v) < u ? "tenue" : v > 0 ? "verde" : "rojo");
  const manana = r.filas?.length ? `<p class="tenue"><b>Anoche:</b> cómo cerraron los ADRs contra el cierre local y cuánto le falta hoy a cada acción para ponerse al día (vale en la mañana).</p>
    <div class="tabla-scroll"><table><tr><th>Acción</th><th class="n">ADR anoche</th><th class="n">Hoy</th><th class="n">Le falta</th></tr>
    ${r.filas.map((x) => `<tr><td><span class="link" data-abrir-debate="${esc(x.ticker)}">${esc(x.ticker)}</span> <span class="tenue">${esc(x.adr)}</span></td>
      <td class="n">${pct(x.brecha, 1)}</td><td class="n">${pct(x.hoy, 1)}</td><td class="n" style="color:var(--${color(x.resta, 1.5)})"><b>${pct(x.resta, 1)}</b></td></tr>`).join("")}</table></div>` : "";
  const vivo = r.vivo?.length ? `<p class="tenue" style="margin-top:10px"><b>En vivo:</b> lo que el ADR (con el CCL) se movió hoy de más o de menos que la acción local. Positivo = la local quedó atrás.</p>
    <div class="tiras">${r.vivo.map((x) => `<span class="chip ${color(x.brecha) === "verde" ? "verde" : color(x.brecha) === "rojo" ? "rojo" : ""}">${esc(x.ticker)} ${pct(x.brecha, 1)}</span>`).join("")}</div>` : "";
  const e = r.estadistica, p = e?.plazos || {}, fila = (k, t) => p[k]?.casos ? `<tr><td>${t}</td><td class="n">${num(p[k].aciertos / p[k].casos * 100, 0)}%</td><td class="n">${pct(p[k].suma_ret / p[k].casos, 2)}</td><td class="n">${num(p[k].casos, 0)}</td></tr>` : "";
  const est = e ? `<p class="tenue" style="margin-top:10px"><b>Estadística propia</b> (desde ${esc(fecha(e.desde))}, ${e.dias} días): cuando la brecha pasó 1%, cuánto se movió la acción local hacia el lado del ADR.</p>
    <div class="tabla-scroll"><table><tr><th>Después de</th><th class="n">Acierta</th><th class="n">Promedio</th><th class="n">Casos</th></tr>
    ${fila("30", "30 minutos")}${fila("60", "1 hora")}${fila("cierre", "al cierre")}</table></div>` : `<p class="tenue" style="margin-top:10px">Estadística propia: se arma sola con una foto por ronda; el primer resultado sale hoy al cierre.</p>`;
  $("#adr").innerHTML = `<div class="card eco"><div class="fila"><b>🌙 ADRs en Nueva York</b><span class="tenue">${esc(r.hora)}</span></div>${manana}${vivo}${est}</div>`;
}

// ---------- calendario de eventos ----------
const ICONO_EV = { cobro: "💵", balance: "📊", dividendo: "💰", macro: "🏛️", licitacion: "🏦" };
const DIAS_TXT = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
let SOLO_MIO = true;
function diaTxt(f) { const d = new Date(f + "T12:00:00"); const n = Math.round((d - new Date(HOY() + "T12:00:00")) / 864e5);
  return n === 0 ? "Hoy" : n === 1 ? "Mañana" : `${DIAS_TXT[d.getDay()]} ${fecha(f)}`; }
function filaEvento(e) {
  return `<div class="evento ${e.fuerte ? "fuerte" : ""}"><span class="ev-ic">${ICONO_EV[e.tipo] || "•"}</span>
    <span>${e.ticker && e.ticker !== "AL/GD" ? `<b class="link" data-abrir-debate="${esc(e.ticker)}">${esc(e.ticker)}</b> ` : ""}${e.link ? `<a href="#" data-doc="${esc(e.link)}" data-doc-n="${esc(e.nombre)}">${esc(e.nombre)}</a>` : esc(e.nombre)}${e.fuerte ? ' <span class="chip rojo">ese día no se abren posiciones</span>' : ""}</span></div>`;
}
function pintarEventos() {
  const evs = (ESTADO.estado?.eventos || []).filter((e) => !SOLO_MIO || e.mio || e.tipo === "cobro" || e.tipo === "macro");
  const porDia = {}; for (const e of evs) (porDia[e.fecha] ||= []).push(e);
  $("#eventos").innerHTML = `<label class="check"><input type="checkbox" id="solo-mio" ${SOLO_MIO ? "checked" : ""}> Solo lo mío y lo que mueve al mercado</label>` +
    (Object.keys(porDia).length ? Object.entries(porDia).map(([f, xs]) => `<div class="dia"><div class="dia-tit">${diaTxt(f)}</div>${xs.map(filaEvento).join("")}</div>`).join("")
      : '<p class="tenue">Sin eventos en los próximos 45 días.</p>') +
    '<p class="tenue">🏦 licitaciones (ONs, fideicomisos, Tesoro, provincias; fuente MAE) · 💵 cobros de bonos y ONs · 📊 balances · 💰 dividendos · 🏛️ inflación, Reserva Federal y otras fechas macro. Antes de un balance la mesa no propone entrar en ese papel.</p>';
  $("#solo-mio").onchange = (ev) => { SOLO_MIO = ev.target.checked; pintarEventos(); };
  // Hoy: lo de los próximos 7 días
  const lim = new Date(Date.now() + 7 * 864e5).toLocaleDateString("en-CA", { timeZone: "America/Argentina/Buenos_Aires" });
  const sem = (ESTADO.estado?.eventos || []).filter((e) => e.fecha <= lim && e.tipo !== "licitacion" && (e.mio || e.tipo === "macro" || e.tipo === "cobro"));
  pintarLicitaciones(lim);
  $("#eventos-semana").innerHTML = sem.length ? `<h2 class="ir" data-ir="lista|#cal-vista|eventos">Esta semana <span class="tenue">· ver calendario ›</span></h2><div class="card">${sem.slice(0, 8).map((e) =>
    `<div class="evento ${e.fuerte ? "fuerte" : ""}"><span class="ev-ic">${ICONO_EV[e.tipo] || "•"}</span><span><b>${diaTxt(e.fecha)}</b> · ${e.ticker && e.ticker !== "AL/GD" ? esc(e.ticker) + " · " : ""}${esc(e.nombre)}</span></div>`).join("")}</div>` : "";
}
const CHIP_LIC = { ON: "verde", Tesoro: "azul", Provincia: "azul", Fideicomiso: "", VCP: "", Otra: "" };
function pintarLicitaciones(lim) {
  const hoy = HOY();
  const ahora = new Date().toLocaleTimeString("en-GB", { timeZone: "America/Argentina/Buenos_Aires", hour: "2-digit", minute: "2-digit" });
  const xs = (ESTADO.estado?.eventos || []).filter((e) => e.tipo === "licitacion" && e.fecha >= hoy && e.fecha <= lim);
  const nots = ESTADO.estado?.licitaciones_noticias || [];
  const av = ESTADO.estado?.licitaciones_avisos || {};
  if (!xs.length && !nots.length && !(av.anuncios || []).length && !(av.resultados || []).length) { $("#licitaciones-hoy").innerHTML = ""; return; }
  const TIT = { moneda: "Moneda", integracion: "Se paga con", pago: "Paga en", tasa: "Tasa", margen: "Margen", vencimiento: "Vencimiento", amortizacion: "Amortización",
    intereses: "Pago de intereses", emision: "Emisión y liquidación", periodo: "Período de licitación", minimo: "Monto mínimo", precio: "Precio de emisión",
    calificacion: "Calificación", garantia: "Garantía", vn_emitido: "Monto emitido", ofertado: "Ofertas recibidas", margen_corte: "Margen de corte",
    tasa_corte: "Tasa de corte", factor_prorrateo: "Prorrateo", duration: "Duration" };
  const doc = (n, ic) => {
    const ca = n.campos || {};
    const filas = Object.entries(TIT).filter(([k]) => ca[k]).map(([k, t]) => `<tr><td><b>${t}</b></td><td>${esc(ca[k])}</td></tr>`).join("");
    const cab = `<span class="ev-ic">${ic}</span><span><b>${esc(fecha(n.fecha))}</b> · ${esc(n.titulo)}</span>`;
    const boton = n.link ? `<button class="chico" data-doc="${esc(n.link)}" data-doc-n="${esc(n.titulo)}">📄 Abrir documento</button>` : "";
    if (!n.resumen && !filas) return `<div class="evento">${cab}</div>${boton ? `<div class="lic-det">${boton}</div>` : ""}`;
    return `<details class="lic"><summary class="evento">${cab}<span class="tenue lic-mas">ver resumen ›</span></summary><div class="lic-det">
      ${n.resumen ? `<p style="margin:6px 0"><b>En resumen:</b> ${esc(n.resumen)}</p>` : ""}${filas ? `<div class="tabla-scroll"><table class="ficha">${filas}</table></div>` : ""}${boton}</div></details>`;
  };
  const deHoy = xs.filter((e) => e.fecha === hoy), prox = xs.filter((e) => e.fecha > hoy);
  const estado = (e) => !e.hora_cierre ? "" : ahora < e.hora_inicio ? `<span class="chip">abre ${esc(e.hora_inicio)}</span>`
    : ahora <= e.hora_cierre ? `<span class="chip verde">abierta hasta ${esc(e.hora_cierre)}</span>` : '<span class="chip rojo">cerró</span>';

  const detalle = (e) => {
    const ca = e.ficha?.campos || {};
    const filas = Object.entries(TIT).filter(([k]) => ca[k]).map(([k, t]) => `<tr><td><b>${t}</b></td><td>${esc(ca[k])}</td></tr>`).join("");
    const docs = (e.documentos || []).map((d) => `<div class="evento"><span class="ev-ic">📄</span><span><a href="#" data-doc="${esc(d.url)}" data-doc-n="${esc(d.titulo)}">${esc(d.titulo)}</a> <span class="tenue">${esc(fecha(d.fecha))}</span></span></div>`).join("");
    if (!e.resumen && !filas && !docs) return "";
    return `${e.resumen ? `<p style="margin:6px 0"><b>En resumen:</b> ${esc(e.resumen)}</p>` : ""}
      ${filas ? `<div class="tabla-scroll"><table class="ficha">${filas}</table></div>` : ""}
      ${docs ? `<p class="tenue" style="margin:8px 0 2px">Documentos (aviso, suplemento, prospecto):</p>${docs}` : ""}
      <p class="tenue">Resumen armado con el aviso de suscripción publicado en A3. Antes de ofertar, confirmá las condiciones en el suplemento.</p>`;
  };
  const fila = (e, conDia) => {
    const cab = `<span class="ev-ic">🏦</span><span>${conDia ? `<b>${diaTxt(e.fecha)}</b> · ` : ""}<span class="chip ${CHIP_LIC[e.clase] || ""}">${esc(e.clase)}</span> ${esc(e.nombre)}
      ${e.emisor ? `<span class="tenue"> · Emisor: ${esc(e.emisor)}</span>` : ""} ${e.fecha === hoy ? estado(e) : ""}</span>`;
    // 12/11: toda licitación se puede abrir; si todavía no hay aviso publicado, se muestra lo que dio el MAE
    const basico = [["Emisor", e.emisor], ["Moneda", e.moneda], ["Monto a licitar", e.monto > 1 ? num(e.monto, 0) : null], ["Qué se licita", e.licita],
      ["Horario", e.hora_cierre ? `${e.hora_inicio} a ${e.hora_cierre} h` : null], ["Liquida", e.liquidacion ? fecha(e.liquidacion) : null],
      ["Modalidad", e.modalidad], ["Colocadores", e.colocador], ["Estado", e.estado]].filter(([, v]) => v);
    const det = detalle(e) || `${basico.length ? `<div class="tabla-scroll"><table class="ficha">${basico.map(([t, v]) => `<tr><td><b>${t}</b></td><td>${esc(v)}</td></tr>`).join("")}</table></div>` : ""}
      <p class="tenue">${basico.length ? "Datos del calendario del MAE." : "El MAE todavía no publicó el detalle ni el aviso de esta licitación."} ${e.clase === "Provincia" || e.clase === "Tesoro" ? "Las condiciones completas salen en la resolución de llamado a licitación del emisor." : "Las condiciones completas salen en el aviso de suscripción."}</p>`;
    return `<details class="lic"><summary class="evento">${cab}<span class="tenue lic-mas">ver detalle ›</span></summary><div class="lic-det">${det}</div></details>`;
  };
  $("#licitaciones-hoy").innerHTML = `<h2>🏦 Licitaciones${deHoy.length ? " de hoy" : " de la semana"}</h2><div class="card">` +
    (deHoy.length ? deHoy.map((e) => fila(e, false)).join("") : '<p class="tenue">Hoy no hay licitaciones.</p>') +
    (prox.length ? `<p class="tenue" style="margin-top:.6em">Próximas:</p>${prox.slice(0, 6).map((e) => fila(e, true)).join("")}` : "") +
    ((av.anuncios || []).length ? `<p class="tenue" style="margin-top:.6em">Anunciadas en los últimos días (aviso de suscripción o colocación):</p>${av.anuncios.slice(0, 6).map((n) => doc(n, "📣")).join("")}` : "") +
    ((av.resultados || []).length ? `<p class="tenue" style="margin-top:.6em">Resultados (a qué tasa o precio cortó):</p>${av.resultados.slice(0, 6).map((n) => doc(n, "✅")).join("")}` : "") +
    (nots.length ? `<p class="tenue" style="margin-top:.6em">En las noticias (ONs que se licitan por otros sistemas y no figuran en el MAE):</p>${nots.slice(0, 5).map((n) =>
      `<div class="evento"><span class="ev-ic">📰</span><span>${n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener">${esc(n.titulo)}</a>` : esc(n.titulo)}</span></div>`).join("")}` : "") +
    '<p class="tenue">Fuente: calendario público del MAE (A3 Mercados). Para participar se pide al colocador o al bróker antes del cierre.</p></div>';
}
document.querySelectorAll("#cal-vista button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("#cal-vista button").forEach((x) => x.classList.toggle("prim", x === b));
  $("#calendario").style.display = b.dataset.cal === "cobros" ? "" : "none";
  $("#eventos").style.display = b.dataset.cal === "eventos" ? "" : "none";
}));

// ---------- aprendizajes ----------
let APR_TODOS = false;
// ---------- 🔍 compras grandes que la mesa sigue sola (03/12, Clau con CADO) ----------
function pintarComprasGrandes() {
  const box = $("#compras-grandes");
  if (!box) return;
  const xs = ESTADO.estado?.compras_grandes || [];
  if (!xs.length) { box.innerHTML = '<p class="tenue">Todavía no hay compras grandes en seguimiento.</p>'; return; }
  const color = (d) => (d == null || d === 0 ? "" : `style="color:var(--${d > 0 ? "verde" : "rojo"})"`);
  const plazo = (x, k) => { const r = (x.resultados || {})[k]; return r ? `<span ${color(r.dif_pct)}>${pct(r.dif_pct, 1)}</span> ${r.acerto ? "✅" : "❌"}` : "—"; };
  const filas = xs.map((x) => `<tr><td><span class="link" data-cg-debate="${esc(x.ticker)}">${esc(x.ticker)}</span><br><span class="tenue">${esc(fecha(x.fecha))} ${esc(x.hora || "")}</span></td>
    <td>${x.entrar ? '<span class="chip verde">entrar</span>' : '<span class="chip">no entrar</span>'}</td>
    <td class="n">$${num(x.precio_ref)}</td><td class="n">${x.ahora ? "$" + num(x.ahora) : "—"}</td>
    <td class="n" ${color(x.dif_pct)}>${x.dif_pct != null ? pct(x.dif_pct, 1) : "—"}</td>
    <td class="n">${plazo(x, "5")}</td><td class="n">${plazo(x, "20")}</td></tr>`).join("");
  box.innerHTML = `<div class="card"><div class="tabla-scroll"><table><tr><th>Papel</th><th>La mesa dijo</th><th class="n">Precio de referencia</th><th class="n">Ahora</th><th class="n">Variación</th><th class="n">A la semana</th><th class="n">Al mes</th></tr>${filas}</table></div>
    <p class="tenue" style="margin-top:.6em">✅ la mesa acertó, ❌ se equivocó (contando 1,2% de comisión): un "no entrar" acierta si comprando no se ganaba nada; un "entrar", si se ganaba.</p></div>`;
  box.querySelectorAll("[data-cg-debate]").forEach((e) => (e.onclick = () => abrirDebate(e.dataset.cgDebate)));
}

function pintarAprendizajes() {
  const xs = [...(ESTADO.estado?.aprendizajes || [])].sort((a, b) => String(b.fecha).localeCompare(String(a.fecha)));
  if (!xs.length) { $("#aprendizajes").innerHTML = '<p class="tenue">Todavía no hay aprendizajes registrados.</p>'; return; }
  const ver = APR_TODOS ? xs : xs.slice(0, 5);
  const reglas = ESTADO.estado?.reglas || [];
  const regTxt = reglas.length ? `<details class="card reglas" open><summary><b>📜 Reglas de la mesa</b> <span class="tenue">· las cumplen todos los agentes, sin excepción</span></summary><ol>${reglas.map((r) => `<li>${esc(r)}</li>`).join("")}</ol></details>` : "";
  $("#aprendizajes").innerHTML = regTxt + `<div class="card">${ver.map((a) => `<details class="lic apr"><summary class="evento"><span class="ev-ic">📌</span>
      <span><b>${esc(fecha(String(a.fecha)))}</b> · ${esc(a.caso)}</span><span class="tenue lic-mas">ver ›</span></summary>
      <div class="lic-det"><p class="tenue">${esc(a.que_paso)}</p><p><b>Lección:</b> ${esc(a.leccion)}</p><p><b>Cambio:</b> ${esc(a.cambio)}</p></div></details>`).join("")}
    ${xs.length > 5 ? `<p><button class="chico" id="apr-todos">${APR_TODOS ? "Ver solo los últimos 5" : `Ver los ${xs.length} aprendizajes`}</button></p>` : ""}</div>`;
  const b = $("#apr-todos"); if (b) b.onclick = () => { APR_TODOS = !APR_TODOS; pintarAprendizajes(); };
}

// ---------- simulación en papel ----------
const ORIGEN = { corto: "Corto", mediano: "Mediano", jefe: "Comité" };
const ESTADO_SIM = { abierta: "Abierta", pendiente: "Esperando precio", objetivo: "Llegó al objetivo", stop: "Tocó el stop", plazo: "Venció el plazo", no_se_dio: "No se dio" };
const plata = (x) => (x === null || x === undefined ? "—" : `${x < 0 ? "-" : ""}$${num(Math.abs(x), 0)}`);
let SIM_VISTA = "abiertas";
function tablaStats(obj, nombres = {}) {
  const filas = Object.entries(obj || {}).filter(([, v]) => v.cerradas);
  if (!filas.length) return '<p class="tenue">Todavía no hay operaciones cerradas.</p>';
  return `<div class="tabla-scroll"><table><tr><th></th><th class="n">Cerradas</th><th class="n">Ganadoras</th><th class="n">Prom.</th><th class="n">Resultado</th></tr>
    ${filas.sort((a, b) => b[1].ganancia - a[1].ganancia).map(([k, v]) => `<tr><td>${esc(nombres[k] || k)}</td><td class="n">${v.cerradas}</td><td class="n">${num(v.ganadoras_pct, 0)}%</td>
    <td class="n">${pct(v.promedio_pct, 1)}</td><td class="n" style="color:var(--${v.ganancia >= 0 ? "verde" : "rojo"})">${plata(v.ganancia)}</td></tr>`).join("")}</table></div>`;
}
// informe como el de los fondos (quantstats): no solo cuánto ganó, sino con cuánto riesgo y si es suerte
function informeSim(cs) {
  if (cs.length < 3) return "";
  const xs = cs.slice().sort((a, b) => String(a.fecha_cierre).localeCompare(String(b.fecha_cierre))).map((p) => p.ganancia_pct);
  const gan = xs.filter((x) => x > 0), per = xs.filter((x) => x <= 0), sum = (a) => a.reduce((s, x) => s + x, 0);
  let acum = 0, pico = 0, caida = 0, racha = 0, peorRacha = 0;
  for (const x of xs) { acum += x; pico = Math.max(pico, acum); caida = Math.min(caida, acum - pico); racha = x <= 0 ? racha + 1 : 0; peorRacha = Math.max(peorRacha, racha); }
  const media = sum(xs) / xs.length, sd = Math.sqrt(sum(xs.map((x) => (x - media) ** 2)) / xs.length) || 1e-9;
  const tt = media / sd * Math.sqrt(xs.length);
  const pf = per.length ? sum(gan) / Math.abs(sum(per)) : null, pay = gan.length && per.length ? (sum(gan) / gan.length) / Math.abs(sum(per) / per.length) : null;
  const veredicto = xs.length < 20 ? ["", `Con ${xs.length} operaciones todavía no alcanza para saber si es habilidad o suerte (hacen falta unas 20).`]
    : tt >= 2 ? ["verde", "La ganancia es consistente: es difícil que sea suerte."] : tt <= -2 ? ["rojo", "Pierde de forma consistente: hay que revisar qué se está proponiendo."]
    : ["amar", "Todavía no se distingue de la suerte."];
  const fila = (t, v, ayuda) => `<tr><td>${t}<br><span class="tenue" style="font-size:12px">${ayuda}</span></td><td class="n"><b>${v}</b></td></tr>`;
  return `<details class="dia-pron"><summary><b>📊 Informe profesional</b> <span class="tenue">· ${xs.length} operaciones cerradas</span></summary>
    <div class="tabla-scroll"><table>
      ${fila("Peor caída acumulada", pct(caida, 1), "lo máximo que llegó a perder desde su mejor momento")}
      ${fila("Ganancia promedio / pérdida promedio", pay ? num(pay, 2) + " a 1" : "—", "más de 1 = cuando gana, gana más de lo que pierde cuando pierde")}
      ${fila("Factor de ganancia", pf ? num(pf, 2) : "—", "todo lo ganado dividido todo lo perdido; arriba de 1,5 es bueno")}
      ${fila("Mejor y peor operación", `${pct(Math.max(...xs), 1)} / ${pct(Math.min(...xs), 1)}`, "")}
      ${fila("Peor racha", `${peorRacha} perdedora${peorRacha === 1 ? "" : "s"} seguidas`, "para estar preparado: va a volver a pasar")}
      ${fila("Promedio por operación", pct(media, 2), "con comisiones")}
    </table></div><p><span class="chip ${veredicto[0]}">${esc(veredicto[1])}</span></p></details>`;
}

async function pintarSimulacion() {
  const box = $("#simulacion");
  let d; try { d = await api("simulacion"); } catch (_) { box.innerHTML = '<p class="tenue">Sin datos de simulación.</p>'; return; }
  const r = d.resumen || {}, t = r.total || {};
  SIM_RES = r; pintarResumenHoy(); pintarOportunidades();
  const col = (x) => `color:var(--${(x || 0) >= 0 ? "verde" : "rojo"})`;
  const activa = (p) => ["abierta", "pendiente"].includes(p.estado);
  const ok = (p) => p.aprobada || p.origen === "jefe";
  const lista = d.posiciones.filter((p) => SIM_VISTA === "observacion" ? !ok(p)
    : ok(p) && (SIM_VISTA === "abiertas" ? activa(p) : !activa(p)));
  const obs = r.observacion || {};
  const item = (p) => {
    const abierta = p.estado === "abierta", g = abierta ? p.ganancia_actual : p.ganancia, gp = abierta ? p.ganancia_pct_actual : p.ganancia_pct;
    const ref = abierta ? `ahora ${num(p.ultimo)}` : p.salida ? `salió ${num(p.salida)}` : `límite ${num(p.entrada)}`;
    return `<div class="item"><div class="item-cab"><b class="link" data-abrir-debate="${esc(p.ticker)}">${esc(p.ticker)}</b>
        <span class="chip ${p.origen === "jefe" ? "" : p.semaforo === "verde" ? "verde" : p.semaforo === "rojo" ? "rojo" : "amar"}">${esc(ORIGEN[p.origen] || p.origen)}</span>
        <span class="item-precio">${g === undefined ? "" : `<b style="${col(g)}">${plata(g)}</b> <span class="tenue">${pct(gp, 1)}</span>`}</span></div>
      ${p.estado === "abierta" && p.ultimo ? `<div class="item-det">Precio ${pct((p.ultimo / p.entrada - 1) * 100, 1)} · con comisión ${pct(gp, 1)} (necesita +1,2% para empatar)</div>` : ""}
      <div class="item-det">${esc(ESTADO_SIM[p.estado] || p.estado)} · ${num(p.nominales, 0)} nom. · compra ${p.moneda === "USD" ? "US$" : ""}${num(p.entrada)} → ${ref} · objetivo ${num(p.objetivo)} / stop ${num(p.stop)}</div>
      <div class="item-det">${esc(p.setup)} · desde ${esc(p.fecha)}${p.fecha_cierre ? ` hasta ${esc(p.fecha_cierre)}` : ""}</div></div>`;
  };
  box.innerHTML = `<div class="grilla">
      <div class="met"><span>Resultado cerradas</span><b style="${col(t.ganancia)}">${t.cerradas ? plata(t.ganancia) : "—"}</b></div>
      <div class="met"><span>Ganadoras</span><b>${t.cerradas ? num(t.ganadoras_pct, 0) + "%" : "—"}</b></div>
      <div class="met"><span>Promedio por operación</span><b>${t.cerradas ? pct(t.promedio_pct, 1) : "—"}</b></div>
      <div class="met"><span>Abiertas (${r.abiertas || 0})</span><b style="${col(r.latente)}">${plata(r.latente || 0)}</b></div></div>
    ${informeSim(d.posiciones.filter((p) => ok(p) && !activa(p) && p.ganancia_pct != null && p.fecha_cierre))}
    <p class="tenue">Solo lo que la mesa te mostró: ${t.cerradas || 0} cerradas · ${r.pendientes || 0} esperando precio · ${r.no_se_dieron || 0} no se dieron.</p>
    <div class="tiras"><button class="chico ${SIM_VISTA === "abiertas" ? "prim" : ""}" data-simv="abiertas">Abiertas</button><button class="chico ${SIM_VISTA === "cerradas" ? "prim" : ""}" data-simv="cerradas">Cerradas</button><button class="chico ${SIM_VISTA === "observacion" ? "prim" : ""}" data-simv="observacion">En observación</button></div>
    ${SIM_VISTA === "observacion" ? `<p class="tenue">Las que la mesa NO te mostró (sin confirmación de otros analistas, o de antes del comité). Se siguen midiendo para saber si el filtro acierta${obs.cerradas ? `: ${obs.cerradas} cerradas, ${plata(obs.ganancia)} (${pct(obs.promedio_pct, 1)} prom.)` : ""}.</p>` : ""}
    ${lista.slice(0, 40).map(item).join("") || `<p class="tenue">${SIM_VISTA === "abiertas" ? "No hay operaciones simuladas abiertas: se abren solas cuando aparece una oportunidad." : "Todavía no cerró ninguna."}</p>`}
    <details><summary>Resultado por plazo, semáforo y agente</summary>
      <h2>Por plazo</h2>${tablaStats(r.por_origen, ORIGEN)}
      <h2>Por semáforo</h2>${tablaStats(r.por_semaforo, { verde: "Verde", amarillo: "Amarillo", rojo: "Rojo (no recomendadas)" })}
      <h2>Por tipo de oportunidad</h2>${tablaStats(r.por_setup)}
      <h2>Por agente</h2>${tablaStats(r.por_agente, Object.fromEntries(Object.keys(r.por_agente || {}).map((k) => [k, nombreAg(k)])))}
      <p class="tenue">Lo que cotiza en dólares (ej. AL30D) se pasa a pesos con el MEP del día de compra. Ojo: 1.000 nominales de una acción cara invierten mucho más que 1.000 de una barata. Para comparar, mirá el promedio en %.</p>
    </details>`;
  document.querySelectorAll("[data-simv]").forEach((b) => b.onclick = () => { SIM_VISTA = b.dataset.simv; pintarSimulacion(); });
}

// ---------- ranking ----------
async function pintarRanking() {
  const r = await api("ranking");
  const BANDA = { fuerte: "cuando dice fuerte", media: "media", debil: "débil" };
  $("#ranking").innerHTML = r.tabla.length ? (r.tabla.some((f) => f.vs_grupo?.casos) ? '<p class="tenue">⚖️ <b>Mejor que su grupo</b> compara cada opinión con el papel típico de su grupo (acciones, CEDEARs, bonos) a 10 ruedas: 50% es tirar una moneda. Solo informa, no cambia el voto.</p>' : "") + r.tabla.map((f) => {
    const c = f.calibracion || {};
    const niv = f.nivel === "sin_datos" ? "" : `<span class="chip ${f.nivel === "titular" ? "verde" : f.nivel === "banco" ? "rojo" : f.nivel === "a_prueba" ? "amar" : ""}">${esc(f.nivel.replace("_", " "))}</span>`;
    const voto = (f.peso ?? 1) * (c.factor ?? 1);
    const hb = f.habilidad || {}, HB = { probada: ["verde", "✔ habilidad probada"], prometedora: ["amar", "prometedor"], ruido: ["", "todavía es ruido"], mala: ["rojo", "erra de más"] };
    const hbChip = HB[hb.etiqueta] ? ` <span class="chip ${HB[hb.etiqueta][0]}" title="${esc(hb.texto || "")}">${HB[hb.etiqueta][1]}</span>` : "";
    return `<div class="item"><div class="item-cab"><b>${esc(nombreAg(f.agente))}</b>${niv}${hbChip}
        <span class="item-precio"><span class="tenue">voto</span> <b style="color:var(--${voto >= 1 ? "verde" : voto >= 0.6 ? "amar" : "rojo"})">x${num(voto, 1)}</b></span></div>
      <div class="item-det">${c.casos ? `Acierta <b>${num(c.acierto_pct, 0)}%</b> a 10 ruedas · ${pct(c.esperanza_pct, 1)} promedio · ${num(c.casos, 0)} casos (${esc(c.fuente)})` : f.casos ? `Acierta ${num(f.aciertos_pct, 0)}% en ${f.casos} casos` : "Juntando casos todavía"}${f.sim_cerradas ? ` · simulación ${plata(f.sim_ganancia)}` : ""}</div>
      ${f.vs_grupo?.casos ? `<div class="item-det">⚖️ Mejor que su grupo: <b>${num(f.vs_grupo.gana_pct, 0)}%</b> · ${pct(f.vs_grupo.promedio_pct, 1)} de diferencia · ${num(f.vs_grupo.casos, 0)} casos en ${f.vs_grupo.dias} ruedas</div>` : ""}
      ${c.bandas && Object.keys(c.bandas).length ? `<div class="item-det">${Object.entries(c.bandas).map(([b, x]) => `${BANDA[b] || b}: ${num(x.acierto_pct, 0)}%${x.factor != null ? ` (voto x${num(x.factor, 1)})` : ""}`).join(" · ")}</div>` : ""}
      ${hb.texto && hb.etiqueta !== "sin_datos" ? `<div class="item-det">🎲 ${esc(hb.texto)}</div>` : ""}
      ${f.motivo ? `<div class="item-det">${esc(f.motivo)}</div>` : ""}</div>`;
  }).join("") : '<p class="tenue">El ranking arranca cuando los agentes juntan casos (se arma cada viernes).</p>';
  const ens = r.ensenanza || {}, fila = (k, t) => { const x = ens[k]; return x?.casos ? `<tr><td>${t}</td><td class="n">${num(x.aciertos / x.casos * 100, 0)}%</td><td class="n">${pct(x.suma_ret / x.casos, 1)}</td><td class="n">${num(x.casos, 0)}</td></tr>` : ""; };
  $("#ensenanza").innerHTML = Object.keys(ens).length ? `<h2>¿Sirve lo que enseña el Economista?</h2><div class="card">
    <p class="tenue">Señales de los otros agentes en la historia, según si iban a favor o en contra del contexto macro de ese día (a 10 ruedas):</p>
    <div class="tabla-scroll"><table><tr><th></th><th class="n">Acierta</th><th class="n">Promedio</th><th class="n">Casos</th></tr>
    ${fila("a_favor_del_contexto", "A favor del contexto")}${fila("contexto_neutro", "Contexto neutro")}${fila("contra_el_contexto", "En contra del contexto")}</table></div>
    <p class="tenue">Si "a favor" gana más que "en contra", su enseñanza sirve y se mantiene. Se vuelve a medir en cada entrenamiento.</p></div>` : "";
  const ew = r.ensenanza_ws || {}, filaW = (k, t) => { const x = ew[k]; return x?.casos ? `<tr><td>${t}</td><td class="n">${num(x.aciertos / x.casos * 100, 0)}%</td><td class="n">${pct(x.suma_ret / x.casos, 1)}</td><td class="n">${num(x.casos, 0)}</td></tr>` : ""; };
  $("#ensenanza-ws").innerHTML = Object.keys(ew).length ? `<h2>¿Sirve el clima de Wall Street?</h2><div class="card">
    <p class="tenue">Comprar cualquier CEDEAR según el clima de Wall Street de ese día, en 5 años (a 10 ruedas, en dólares):</p>
    <div class="tabla-scroll"><table><tr><th></th><th class="n">Sube</th><th class="n">Promedio</th><th class="n">Casos</th></tr>
    ${filaW("clima_comprador", "Clima comprador")}${filaW("clima_mixto", "Clima mixto")}${filaW("clima_defensivo", "Clima defensivo")}</table></div></div>` : "";
  const j = r.jefe || {};
  const NOMB_J = (k) => k.split("×").map((x) => nombreAg(x).replace("btc_alcista", "Bitcoin alcista").replace("miedo_eeuu", "miedo en Wall Street").replace("rp_subiendo", "riesgo país subiendo")).join(" + ");
  $("#jefe-modelo").innerHTML = j.prueba ? `<h2>Combinaciones (historia): un voto del Comité</h2><div class="card">
    <div class="fila"><b>${j.activo ? "Activo" : "En pausa"}</b><span class="chip ${j.activo ? "verde" : "amar"}">${j.activo ? "elige él" : "sigue la suma de votos"}</span></div>
    <p class="tenue">${esc(j.motivo || "")}</p>
    <div class="tabla-scroll"><table><tr><th>Prueba con datos que no vio (a 20 ruedas)</th><th class="n">Promedio</th><th class="n">Gana más que comisión</th></tr>
      <tr><td>Las que aprueban las combinaciones</td><td class="n">${pct(j.prueba.modelo.prom, 1)}</td><td class="n">${num(j.prueba.modelo.gana_pct, 0)}%</td></tr>
      <tr><td>Las que elige la suma de votos</td><td class="n">${pct(j.prueba.suma_votos.prom, 1)}</td><td class="n">${num(j.prueba.suma_votos.gana_pct, 0)}%</td></tr>
      <tr><td>Todas las ideas de los agentes</td><td class="n">${pct(j.prueba.todas.prom, 1)}</td><td class="n">${num(j.prueba.todas.gana_pct, 0)}%</td></tr></table></div>
    ${(j.aprendio || []).length ? `<p class="tenue"><b>Lo que más pesa en su decisión:</b> ${j.aprendio.slice(0, 5).map(([k, w]) => `${esc(NOMB_J(k))} (${w > 0 ? "suma" : "resta"})`).join(" · ")}</p>` : ""}
    <p class="tenue">Aprendió con ${num(j.casos, 0)} ideas de la historia; se vuelve a entrenar cada semana.</p></div>` : "";
  const ec = r.ensenanza_cripto || {};
  $("#ensenanza-cripto").innerHTML = (ec.btc || ec.brecha) ? `<h2>¿Aporta el agente Cripto?</h2><div class="card">
    ${[["btc", "Bitcoin como termómetro para CEDEARs"], ["brecha", "Dólar cripto como anticipo del CCL"]].map(([k, t]) => ec[k]?.veredicto ?
      `<p><b>${t}:</b> ${esc(ec[k].veredicto)} <span class="chip ${ec[k].sirve ? "verde" : "rojo"}">${ec[k].sirve ? "aporta" : "no aporta"}</span></p>` : "").join("")}</div>` : "";
  const pend = r.pendientes.filter((p) => p.estado === "pendiente");
  $("#capacitacion").innerHTML = pend.length ? pend.map((p) => `<div class="card"><b>${esc(NOMBRES[p.agente])}</b>
    <p class="tenue">Antes: ${esc(JSON.stringify(p.antes))}<br>Después: ${esc(JSON.stringify(p.despues))}</p>
    <p>Con datos que no usó para ajustarse: ${pct(p.fuera_de_muestra.antes_pct)} → ${pct(p.fuera_de_muestra.despues_pct)} por señal (${p.fuera_de_muestra.casos_despues} casos).</p>
    <div class="grilla" style="grid-template-columns:1fr 1fr"><button data-cap="${esc(p.agente)}" data-ok="0">Rechazar</button><button class="prim" data-cap="${esc(p.agente)}" data-ok="1">Aprobar cambio</button></div></div>`).join("")
    : '<p class="tenue">No hay cambios pendientes. La capacitación corre el primer día hábil de cada mes.</p>';
  document.querySelectorAll("[data-cap]").forEach((b) => b.onclick = async () => { await post("capacitacion", { agente: b.dataset.cap, aprobar: b.dataset.ok === "1" }); toast("Listo"); pintarRanking(); });
  $("#calificadoras").innerHTML = r.calificadoras.length ? r.calificadoras.map((c) => `<p>• ${esc(c.fecha)} — ${esc(c.agencia)} ${esc(c.emisor)}: ${esc(c.antes)} → ${esc(c.despues)} ${esc(c.perspectiva || "")}</p>`).join("")
    : '<p class="tenue">Sin cambios de nota registrados.</p>';
}

// ---------- consultor gratis ----------
let PANEL = null;
async function panel() { if (!PANEL) PANEL = await api("panel"); return PANEL; }
const MESES = { E: 1, F: 2, M: 3, A: 4, Y: 5, J: 6, L: 7, G: 8, S: 9, O: 10, N: 11, D: 12 };
function vtoLetra(tk) { const m = tk.match(/^[STX](\d{2})([EFMAYJLGSOND])(\d)$/); if (!m) return null;
  const d = new Date(2020 + +m[3], MESES[m[2]] - 1, +m[1]); return isNaN(d) ? null : d; }
const media = (a, n) => a.length >= n ? a.slice(-n).reduce((x, y) => x + y, 0) / n : null;
function rsi(c, n = 14) { if (c.length < n + 1) return null; let s = 0, b = 0;
  for (let i = c.length - n; i < c.length; i++) { const d = c[i] - c[i - 1]; if (d > 0) s += d; else b -= d; }
  return b === 0 ? 100 : 100 - 100 / (1 + s / b); }
// lectura técnica con el historial guardado (sin consultas a IOL)
function lecturaTecnica(t, hist) {
  const [ult, , compra, venta] = t;
  if (!hist.length) return null;
  const c = hist.map((v) => v.cierre).concat([ult]);
  const m20 = media(c, 20), m50 = media(c, 50), r = rsi(c);
  const u60 = hist.slice(-60), min60 = Math.min(...u60.map((v) => v.minimo)), max60 = Math.max(...u60.map((v) => v.maximo));
  const pos = (ult - min60) / (max60 - min60 || 1) * 100;
  const spread = compra && venta ? (venta / compra - 1) * 100 : null;
  let veredicto = "Precio neutral", color = "amar"; const porque = [];
  if ((r !== null && r < 35 && pos < 30) || (m20 && ult < m20 * 0.97 && pos < 35)) { veredicto = "Precio bajo: zona de compra"; color = "verde"; }
  else if ((r !== null && r > 70) || pos > 85) { veredicto = "Precio alto: mejor esperar"; color = "rojo"; }
  porque.push(`Está en el ${num(pos, 0)}% del rango de 60 ruedas (${num(min60)} a ${num(max60)}).`);
  if (m20) porque.push(`${ult > m20 ? "Arriba" : "Abajo"} de su media de 20 ruedas (${num(m20)}).`);
  if (m50) porque.push(`${ult > m50 ? "Arriba" : "Abajo"} de su media de 50 ruedas (${num(m50)}): tendencia ${ult > m50 ? "alcista" : "bajista"}.`);
  if (r !== null) porque.push(`RSI ${num(r, 0)} (${r < 30 ? "sobrevendido" : r > 70 ? "sobrecomprado" : "normal"}).`);
  if (spread !== null) porque.push(`Spread compra/venta ${num(spread)}%${spread > 1 ? ": poco líquido, usá orden límite" : ""}.`);
  return { veredicto, color, porque };
}

// ---------- hoja Debate ----------
const VEREDICTO = { comprar: ["verde", "Comprar"], esperar: ["amar", "Esperar"], evitar: ["rojo", "Evitar"], neutral: ["", "Neutral"] };
const nombreAg = (a) => NOMBRES[a] || { oportunidades_corto: "Oportunidades (corto)", oportunidades_mediano: "Oportunidades (mediano)" }[a] || a;
const fuerzaTxt = (f) => (f >= 0.7 ? "fuerte" : f >= 0.4 ? "media" : "débil");
function filasAgentes(xs) {
  return xs.map((s) => `<div class="agente"><b>${esc(nombreAg(s.agente))}<br><span class="tenue">${s.veto ? "VETO" : fuerzaTxt(s.fuerza || 0)}</span></b><span>${esc(s.texto)}</span></div>`).join("");
}
async function cargarDisponibles() {
  try {
    const r = await api("debate?t=");
    $("#debates-disp").innerHTML = r.disponibles.map((t) => `<option value="${esc(t)}">`).join("");
    $("#debate-chips").innerHTML = r.disponibles.slice(0, 16).map((t) => `<button type="button" class="chico" data-deb="${esc(t)}">${esc(t)}</button>`).join("");
    document.querySelectorAll("[data-deb]").forEach((b) => b.onclick = () => verDebate(b.dataset.deb));
  } catch (_) {}
}
async function verDebate(tk) {
  const box = $("#debate"); $("#form-debate").ticker.value = tk;
  box.innerHTML = '<p class="tenue">Armando el debate…</p>';
  try {
    const [p, hist, d] = await Promise.all([panel(), api(`historico?t=${encodeURIComponent(tk)}`), api(`debate?t=${encodeURIComponent(tk)}`)]);
    const t = p.titulos?.[tk], e = d.expediente;
    if (!t && !e) {
      box.innerHTML = `<div class="card"><b>${esc(tk)}</b><p class="tenue">${p.fecha ? `No está en los paneles de la última ronda (${esc(p.fecha)} ${esc(p.hora)}).` : "Todavía no hay ronda guardada."} Revisá el ticker (por ejemplo AL30D para la versión en dólares) o pedilo igual: si cotiza, la mesa lo debate en la próxima ronda.</p>
        <button id="btn-pedir-debate" class="prim" style="width:100%">${d.pedido ? "Ya está pedido" : "Pedir debate"}</button></div>`;
      $("#btn-pedir-debate").onclick = async () => { try { toast((await post("debate/pedir", { ticker: tk })).mensaje); } catch (x) { toast("No se pudo: " + x.message); } };
      return;
    }
    const ult = e?.precio?.ultimo ?? t?.[0], vari = e?.precio?.variacion ?? t?.[1];
    const tec = t ? lecturaTecnica(t, hist) : null;
    let html = `<div class="card"><div class="fila"><div><div style="font-size:20px;font-weight:700">${estrella(tk, "Debate")}${esc(tk)}</div>
      <span class="tenue">${e ? `Debate de la ronda ${esc(fecha(e.fecha))} ${esc(e.hora)}` : `Precio de la ronda ${esc(fecha(p.fecha))} ${esc(p.hora)}`}</span></div>
      <div style="text-align:right"><b style="font-size:18px">${num(ult)}</b><br><span class="chip ${vari > 0 ? "verde" : vari < 0 ? "rojo" : ""}">${pct(vari)}</span></div></div></div>`;
    // memoria por papel: lo que pasó las veces anteriores que la mesa tuvo una idea con este papel
    const mem = (ESTADO.estado?.memoria || {})[tk] || [], pen = (ESTADO.estado?.protecciones?.penitencia || {})[tk];
    if (pen) html += `<div class="card" style="border-color:#d29922"><b>⚠️ Viene de perder dos veces</b><p class="tenue" style="margin:4px 0 0">${esc(pen.motivo)}</p></div>`;
    if (mem.length) html += `<div class="card"><b>📓 La última vez con ${esc(tk)}</b>${mem.map((m) => `<div class="evento"><span class="ev-ic">${m.ok ? "✅" : "❌"}</span><span>${esc(m.texto)}</span></div>`).join("")}</div>`;
    if (e) {
      const [col, eti] = VEREDICTO[e.supervisor.veredicto] || VEREDICTO.neutral;
      html += `<div class="card sup ${col}"><div class="fila"><b>Opinión del supervisor</b><span class="chip ${col}">${eti}</span></div>
        <p style="font-size:16px;font-weight:600;margin:8px 0">${esc(e.supervisor.titulo)}</p>
        ${e.supervisor.detalle.map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}
        ${e.jefe ? `<p><b>Comité:</b> ${e.jefe.decision === "propuesta" ? "la aprobó" : "no la aprobó"}${e.jefe.texto ? ` — ${esc(e.jefe.texto)}` : ""}</p>` : ""}</div>`;
      html += `<h2>Debate</h2><div class="debate"><b>Alcista:</b> ${esc(e.debate.alcista)}</div><div class="debate baj"><b>Bajista:</b> ${esc(e.debate.bajista)}</div>
        ${e.debate.fuente === "reglas" ? '<p class="tenue">Debate armado con los argumentos de los propios analistas (sin IA).</p>' : ""}`;
      html += `<h2>A favor (${e.favor.length})</h2>${e.favor.length ? `<div class="card">${filasAgentes(e.favor)}</div>` : '<p class="tenue">Ningún analista a favor.</p>'}`;
      html += `<h2>En contra (${e.contra.length})</h2>${e.contra.length ? `<div class="card">${filasAgentes(e.contra)}</div>` : '<p class="tenue">Ningún analista en contra.</p>'}`;
      if (e.neutral.length) html += `<details><summary>Neutrales (${e.neutral.length})</summary><div class="card">${filasAgentes(e.neutral)}</div></details>`;
      if ((e.ratios || []).length) html += `<h2>Contra sus pares (ratios)</h2><div class="card">${e.ratios.map((x) => `<p>• ${esc(x.texto)}</p>`).join("")}
        <p class="tenue">Dato para rotar sin cambiar de tema: no vota. <span class="link" data-ir="mercado|#ratios">Ver ratios ›</span></p></div>`;
      const det = (e.historiador?.detalle || []).slice().sort((a, b) => b.hasta.localeCompare(a.hasta));
      if (det.length) {
        const fx = (f) => `${f.slice(8, 10)}/${f.slice(5, 7)}/${f.slice(2, 4)}`;
        const celda = (v) => v === undefined ? "<td class=\"n\">—</td>" : `<td class="n" style="color:var(--${v >= 0 ? "verde" : "rojo"})">${pct(v, 1)}</td>`;
        html += `<h2>Gráficos parecidos (Historiador)</h2><div class="card"><p class="tenue">Momentos en que ${esc(tk)} dibujó una forma parecida a la de las últimas 20 ruedas, y qué hizo después. Sirve para recordar qué pasaba en el país o en la empresa en esas fechas.</p>
          <div class="tabla-scroll"><table><tr><th>Tramo</th><th class="n">Parecido</th><th class="n">5 ruedas</th><th class="n">10</th><th class="n">20</th></tr>
          ${det.map((d) => `<tr><td>${fx(d.desde)} → ${fx(d.hasta)}</td><td class="n">${num(d.correlacion * 100, 0)}%</td>${celda(d.despues["5"])}${celda(d.despues["10"])}${celda(d.despues["20"])}</tr>`).join("")}</table></div>
          ${det.length < 5 ? '<p class="tenue">Pocos casos: tomalo como contexto, no como regla.</p>' : ""}</div>`;
      }
      if (e.plan) {
        const r = e.riesgo || {};
        html += `<h2>Plan de Riesgo</h2><div class="card"><div class="grilla">
          <div class="met"><span>Entrada</span><b>${num(e.plan.entrada)}</b></div><div class="met"><span>Objetivo</span><b style="color:var(--verde)">${num(e.plan.objetivo)}</b></div>
          <div class="met"><span>Stop</span><b style="color:var(--rojo)">${num(e.plan.stop)}</b></div><div class="met"><span>Relación neta</span><b>${num(r.r_neto)}R</b></div></div>
          <p class="tenue">${r.ok ? "Pasa los filtros de Riesgo." : "No pasa Riesgo: " + esc((r.motivos || []).join(" "))} ${esc((r.avisos || []).join(" "))}</p></div>`;
      }
    } else {
      const sen = (ESTADO.estado?.senales || []).filter((s) => s.ticker === tk);
      html += `<div class="card"><b>Todavía no hay debate completo de ${esc(tk)}.</b>
        <p class="tenue">${d.pedido ? "Ya está pedido: sale en la próxima ronda (en horario de mercado, hasta 5 minutos)." : "Pedilo y en la próxima ronda los analistas lo discuten y el supervisor opina."}</p>
        ${sen.length ? `<p class="tenue">Mientras tanto, lo que ya dijeron:</p>${filasAgentes(sen)}` : ""}</div>`;
    }
    if (tec) html += `<h2>Precio de entrada (técnico)</h2><div class="card"><div class="fila"><b>${esc(tk)}</b><span class="chip ${tec.color}">${tec.veredicto}</span></div>
      ${tec.porque.map((x) => `<p class="tenue">• ${esc(x)}</p>`).join("")}</div>`;
    else if (t) html += '<p class="tenue">Sin historial guardado todavía para la lectura técnica: al pedir el debate, la mesa lo carga.</p>';
    html += `<button id="btn-pedir-debate" class="${e ? "" : "prim"}" style="width:100%;margin-top:10px">${e ? "Actualizar debate" : "Pedir debate completo"}</button>
      <p class="tenue">Es el análisis de la mesa, no una recomendación. La orden la decidís y cargás vos.</p>`;
    box.innerHTML = html;
    $("#btn-pedir-debate").onclick = async () => {
      try { const r = await post("debate/pedir", { ticker: tk }); toast(r.mensaje); } catch (x) { toast("No se pudo: " + x.message); }
    };
  } catch (x) { box.innerHTML = `<p class="tenue">No se pudo: ${esc(x.message)}</p>`; }
}
function abrirDebate(tk) { document.querySelector('.tabs button[data-v="asistente"]').click(); verDebate(tk); }
document.addEventListener("click", (ev) => { const b = ev.target.closest("[data-abrir-debate]"); if (b) abrirDebate(b.dataset.abrirDebate); });
// accesos directos: tocar un número o un chip lleva a su detalle (vista|#lugar|extra)
function irYResaltar(vista, sel) {
  irA(vista);
  setTimeout(() => { const el = sel && $(sel); if (!el) return; el.scrollIntoView({ behavior: "smooth", block: "start" });
    el.classList.remove("resaltar"); void el.offsetWidth; el.classList.add("resaltar"); }, 120);
}
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-ir]"); if (!b) return;
  const [vista, sel, extra] = b.dataset.ir.split("|");
  if (extra === "ops") {  // si no hay de corto pero sí de mediano, mostrar las de mediano
    const o = ESTADO.estado?.oportunidades || {};
    if (!(o[PLAZO] || []).length) { const otro = PLAZO === "corto" ? "mediano" : "corto"; if ((o[otro] || []).length) document.querySelector(`#ops-plazo [data-plazo="${otro}"]`)?.click(); }
  }
  if (extra === "eventos") document.querySelector('#cal-vista [data-cal="eventos"]')?.click();
  const g = sel && $(sel)?.closest(".m-grupo");  // si está en un grupo de Mercado oculto, se muestra
  if (g && g.classList.contains("oculto")) verGrupoMercado(g.dataset.g);
  irYResaltar(vista, sel);
});
document.addEventListener("click", (ev) => { const b = ev.target.closest("[data-ir-pron]"); if (!b) return;
  if (b.dataset.irPron && b.dataset.irPron !== "1") { FILTRO_ORIG = b.dataset.irPron; FILTRO_PRON = "todos"; pintarPronosticos(); }
  irA("ranking"); setTimeout(() => (FILTRO_ORIG ? $("#filtro-pron") : $("#titulo-pronosticos"))?.scrollIntoView({ behavior: "smooth" }), 100); });
$("#form-debate").addEventListener("submit", (ev) => { ev.preventDefault(); verDebate(ev.target.ticker.value.trim().toUpperCase()); });
$("#form-letras").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const mes = ev.target.mes.value; const box = $("#lista-letras");
  const p = await panel(); const hoy = new Date();
  const limite = mes ? new Date(+mes.slice(0, 4), +mes.slice(5, 7), 0) : null;
  const filas = Object.entries(p.titulos || {}).filter(([, x]) => x[4] === "letras").map(([tk, x]) => ({ tk, v: vtoLetra(tk), x }))
    .filter((f) => f.v && f.v > hoy && (!limite || f.v <= limite)).sort((a, b) => a.v - b.v);
  box.innerHTML = filas.length ? `<div class="tabla-scroll"><table><tr><th>Ticker</th><th>Vence</th><th class="n">Días</th><th class="n">Precio</th><th class="n">Día</th></tr>
    ${filas.map((f) => `<tr><td>${esc(f.tk)}</td><td>${f.v.toLocaleDateString("es-AR")}</td><td class="n">${Math.round((f.v - hoy) / 864e5)}</td><td class="n">${num(f.x[0], 3)}</td><td class="n">${pct(f.x[1])}</td></tr>`).join("")}</table></div>
    <p class="tenue">Para saber cuánto cobrás y la tasa de cada una, preguntame en el chat de Claude: lo calculo con IOL en vivo.</p>`
    : '<p class="tenue">No hay letras con precio que venzan antes de esa fecha.</p>';
});
api("asistente/estado").then((r) => { if (r.activo) { $("#asistente-ia").style.display = "block"; $("#asistente-gratis").style.display = "none"; } }).catch(() => {});

// ---------- asistente ----------
let CHAT = [];
try { CHAT = JSON.parse(localStorage.getItem("mesa_chat") || "[]"); } catch (_) { CHAT = []; }
const guardarChat = () => { try { localStorage.setItem("mesa_chat", JSON.stringify(CHAT.slice(-20))); } catch (_) {} };
function md(t) {
  // markdown mínimo y seguro: escapa todo y después aplica negritas, tablas y links
  const lineas = esc(t).split("\n"); let html = "", tabla = [];
  const cerrarTabla = () => { if (!tabla.length) return; const filas = tabla.filter((l) => !/^\|?\s*:?-{2,}/.test(l));
    html += `<div class="tabla-scroll"><table>${filas.map((l, i) => `<tr>${l.replace(/^\||\|$/g, "").split("|").map((c) => i ? `<td>${c.trim()}</td>` : `<th>${c.trim()}</th>`).join("")}</tr>`).join("")}</table></div>`; tabla = []; };
  for (const l of lineas) { if (/^\s*\|/.test(l)) { tabla.push(l.trim()); continue; } cerrarTabla(); html += l + "\n"; }
  cerrarTabla();
  return html.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}
function pintarChat() {
  $("#chat").innerHTML = CHAT.map((m) => `<div class="msg ${m.rol}">${m.rol === "ia" ? md(m.texto) : esc(m.texto)}
    ${m.fuentes?.length ? `<p class="tenue">Fuentes: ${m.fuentes.map((f) => `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.titulo || f.url)}</a>`).join(" · ")}</p>` : ""}</div>`).join("")
    || '<p class="vacio">Todavía no preguntaste nada.</p>';
}
$("#form-chat").addEventListener("submit", async (ev) => {
  ev.preventDefault(); const q = ev.target.pregunta.value.trim(); if (!q) return;
  const historial = CHAT.slice(-8).map((m) => ({ rol: m.rol, texto: m.texto }));
  CHAT.push({ rol: "yo", texto: q }); ev.target.reset(); pintarChat();
  const btn = ev.target.querySelector("button.prim"); btn.disabled = true; $("#chat-info").textContent = "Pensando y buscando datos… (puede tardar 20-60 segundos)";
  try { const r = await post("asistente", { pregunta: q, historial });
    CHAT.push({ rol: "ia", texto: r.respuesta, fuentes: r.fuentes }); $("#chat-info").textContent = `Te quedan ${r.restantes} preguntas hoy.`;
  } catch (e) { CHAT.push({ rol: "ia", texto: `No pude responder: ${e.message}` }); $("#chat-info").textContent = ""; }
  btn.disabled = false; guardarChat(); pintarChat(); window.scrollTo(0, document.body.scrollHeight);
});
$("#btn-chat-borrar").addEventListener("click", () => { CHAT = []; guardarChat(); pintarChat(); });
pintarChat();

// ---------- push ----------
async function registrarPush(pedirPermiso) {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) throw new Error("Este navegador no soporta avisos");
  const { clave } = await api("push/clave"); if (!clave) throw new Error("Falta configurar la clave de avisos");
  const reg = await navigator.serviceWorker.ready;
  if (pedirPermiso ? (await Notification.requestPermission()) !== "granted" : Notification.permission !== "granted") return false;
  const pad = "=".repeat((4 - (clave.length % 4)) % 4), raw = atob((clave + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const nueva = () => reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, (c) => c.charCodeAt(0)) });
  let sub = await reg.pushManager.getSubscription();
  // 19/11: si el servidor dice que esta suscripción venció (Google la dio de baja) o ya no la tiene, se tira y se pide una nueva
  if (sub) {
    try { const st = await post("push/estado", { endpoint: sub.endpoint }); if (st && (st.vencida || !st.registrada)) { await sub.unsubscribe(); sub = null; } } catch (_) {}
  }
  if (!sub) sub = await nueva();
  let r = await post("push/suscribir", sub.toJSON());
  if (r && r.vencida) { await sub.unsubscribe(); sub = await nueva(); r = await post("push/suscribir", sub.toJSON()); }
  // 01/12: que el service worker revise la suscripción solo cada unas horas (Chrome lo permite en la app instalada)
  try {
    if ("periodicSync" in reg && (await navigator.permissions.query({ name: "periodic-background-sync" })).state === "granted")
      await reg.periodicSync.register("revisar-avisos", { minInterval: 3 * 3600e3 });
  } catch (_) {}
  return !!(r && r.ok);
}
$("#btn-push").addEventListener("click", async () => {
  try { toast((await registrarPush(true)) ? "Avisos activados" : "Permiso de avisos denegado"); } catch (e) { toast(`No se pudo: ${e.message}`); }
});
// 12/11: el registro se hace DESPUÉS de desbloquear (antes se intentaba con la app bloqueada y el servidor lo rechazaba).
// Si no hay permiso, queda un cartel fijo arriba con el botón para activarlos (un toast se perdía).
// 19/11: se revisa cada vez que se abre o se vuelve a la app (como mucho cada 5 minutos), no una sola vez: la app instalada
// puede quedar abierta días y la suscripción vencerse en el medio (pasó el 19/11 a las 12:10).
let PUSH_REVISADO = 0;
async function revisarPush() {
  if (Date.now() - PUSH_REVISADO < 5 * 60 * 1000) return; PUSH_REVISADO = Date.now();
  const cartel = (txt, boton) => {
    let el = $("#push-cartel");
    if (!el) { el = document.createElement("div"); el.id = "push-cartel"; el.className = "card"; el.style.borderColor = "#d29922"; $("#v-propuestas").prepend(el); }
    el.innerHTML = `<b>🔕 ${esc(txt)}</b>${boton ? ' <button class="prim chico" id="push-activar">Activar avisos</button>' : ""}`;
    if (boton) $("#push-activar").onclick = async () => {
      try { if (await registrarPush(true)) { el.remove(); toast("✅ Avisos activados en este celular"); } else toast("El celular no dio permiso: activalo en Ajustes del celular › Notificaciones"); }
      catch (e) { toast(`No se pudo: ${e.message}`); }
    };
  };
  try {
    if (typeof Notification === "undefined" || !("PushManager" in window)) return cartel("Este navegador no puede recibir avisos. Abrí la mesa desde la app instalada (pantalla de inicio).", false);
    if (Notification.permission !== "granted") return cartel("Los avisos al celular están apagados: te estás perdiendo las alertas.", true);
    if (!(await registrarPush(false))) return cartel("Los avisos se cortaron y no se pudieron reactivar solos.", true);
    $("#push-cartel")?.remove();
  } catch (e) { cartel(`No se pudieron registrar los avisos (${e.message}).`, true); }
}
// 19/11: canal de respaldo (ntfy, gratis): un tema propio y secreto, guardado en usuario/ntfy (el repo es público: no va al código)
async function pintarRespaldo() {
  const el = $("#respaldo-avisos"); if (!el) return;
  let cfg = {}; try { cfg = await api("usuario/ntfy"); if (Array.isArray(cfg)) cfg = {}; } catch (_) {}
  if (!cfg.tema) {
    el.innerHTML = '<button class="prim chico" id="ntfy-activar">Activar respaldo</button>';
    $("#ntfy-activar").onclick = async () => {
      const r = new Uint8Array(8); crypto.getRandomValues(r);
      const tema = "mesa-clau-" + Array.from(r, (b) => b.toString(16).padStart(2, "0")).join("");
      try { await put("usuario/ntfy", { tema, alta: new Date().toISOString().slice(0, 10) }); pintarRespaldo(); } catch (e) { toast(`No se pudo: ${e.message}`); }
    };
    return;
  }
  el.innerHTML = `<p>✅ Respaldo activo. En la app <b>ntfy</b> (gratis, Play Store), tocá <b>+</b> y suscribite a este tema:</p>
    <p><code id="ntfy-tema" style="user-select:all">${esc(cfg.tema)}</code> <button class="chico" id="ntfy-copiar">Copiar</button> <button class="chico" id="ntfy-probar">Probar</button></p>`;
  $("#ntfy-copiar").onclick = async () => { try { await navigator.clipboard.writeText(cfg.tema); toast("Tema copiado"); } catch (_) { toast(cfg.tema); } };
  $("#ntfy-probar").onclick = async () => {
    try {
      const r = await fetch("https://ntfy.sh", { method: "POST", body: JSON.stringify({ topic: cfg.tema, title: "✅ Mesa de dinero", message: "El respaldo de avisos funciona.", priority: 4 }) });
      toast(r.ok ? "Enviado: te tiene que llegar en ntfy" : `ntfy contestó ${r.status}`);
    } catch (e) { toast(`No se pudo: ${e.message}`); }
  };
}
// 17/11: cada cuánto llega el parte "sin cambios" (las de atención llegan siempre)
async function pintarAvisoRonda() {
  let m = "cada_ronda";
  try { m = (await api("usuario/aviso_ronda"))?.modo || m; } catch (_) {}
  document.querySelectorAll("#aviso-ronda [data-modo]").forEach((b) => {
    b.classList.toggle("prim", b.dataset.modo === m);
    b.onclick = async () => { try { await put("usuario/aviso_ronda", { modo: b.dataset.modo }); toast("Guardado"); pintarAvisoRonda(); } catch (e) { toast(`No se pudo: ${e.message}`); } };
  });
}
$("#btn-analizar").addEventListener("click", async () => {
  try { const r = await post("analizar", {}); toast(r.mensaje || "Ronda pedida"); } catch (e) { toast(`No se pudo: ${e.message}`); }
});

// ---------- carga ----------
async function cargar() {
  try {
    [ESTADO, PROPS, USUARIO.lista, USUARIO.cartera, USUARIO.ons, USUARIO.capital] = await Promise.all([
      api("estado"), api("propuestas"), api("usuario/lista"), api("usuario/cartera"), api("usuario/ons"), api("usuario/capital")]);
    try { FEEDBACK = await api("usuario/feedback_avisos"); if (!Array.isArray(FEEDBACK)) FEEDBACK = []; } catch (_) { FEEDBACK = []; }
    try { const [dc, op] = await Promise.all([api("usuario/decisiones_cartera"), api("usuario/operaciones")]);
      USUARIO.decisiones = Array.isArray(dc) ? {} : dc || {}; USUARIO.operaciones = Array.isArray(op) ? op : []; } catch (_) {}
    pintarEstado(); pintarPropuestas(); pintarUsuario(); pintarAprendizajes(); pintarAnticipos(); try { pintarRentaFija(); } catch (_) {} try { pintarOpciones(); } catch (_) {} pintarRadar(); pintarAviso();
    setTimeout(abrirDecisionPendiente, 600);
    revisarPush(); pintarAvisoRonda(); pintarRespaldo();
    $("#login").style.display = "none"; $("#bloqueo").style.display = "none"; document.querySelector("main").style.display = "";
  } catch (e) {
    if (String(e.message).includes("bloqueada")) { mostrarBloqueo(); return; }
    if (String(e.message).includes("sin acceso")) {
      $("#login").style.display = "block"; document.querySelector("main").style.display = "none";
      $("#sub").textContent = "Ingresá tu clave";
    } else $("#sub").textContent = `No se pudo cargar: ${e.message}`;
  }
}
$("#form-login").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await post("login", { clave: ev.target.clave.value }); ev.target.reset(); BLOQUEADA = false; await cargar().then(cargarDisponibles); pintarRanking().catch(() => {}); pintarSimulacion(); }
  catch (e) { toast(e.message); }
});
// ---------- huella / cara (passkey) ----------
const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const desB64u = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
let BLOQUEADA = false;
let AUTO_INTENTO = false;
function mostrarBloqueo() {
  if (!BLOQUEADA && !AUTO_INTENTO) { AUTO_INTENTO = true; setTimeout(() => desbloquear(true), 300); }  // Android lo pide solo; iPhone necesita tocar el botón
  BLOQUEADA = true;
  $("#bloqueo").style.display = "block"; $("#login").style.display = "none"; document.querySelector("main").style.display = "none";
  $("#sub").textContent = "Bloqueada";
}
async function desbloquear(auto = false) {
  try {
    const r = await post("passkey/reto", {});
    const cred = await navigator.credentials.get({ publicKey: { challenge: desB64u(r.reto), rpId: r.rpId, userVerification: "required", timeout: 60000,
      allowCredentials: r.ids.map((id) => ({ type: "public-key", id: desB64u(id) })) } });
    await post("passkey/verificar", { id: cred.id, authenticatorData: b64u(cred.response.authenticatorData),
      clientDataJSON: b64u(cred.response.clientDataJSON), signature: b64u(cred.response.signature) });
    BLOQUEADA = false; await cargar(); cargarDisponibles(); pintarRanking().catch(() => {}); pintarSimulacion();
    AUTO_INTENTO = false;
  } catch (e) { if (!auto) toast(e.name === "NotAllowedError" ? "Cancelado: probá de nuevo o usá la clave" : "No se pudo: " + e.message); }
}
$("#btn-desbloquear").onclick = () => desbloquear(false);
$("#btn-usar-clave").onclick = () => { $("#bloqueo").style.display = "none"; $("#login").style.display = "block"; };
async function pintarPasskey() {
  try {
    const e = await api("passkey/estado");
    $("#passkey-estado").textContent = e.activa ? `Activada (${e.cantidad} ${e.cantidad === 1 ? "dispositivo" : "dispositivos"}).` : "Desactivada: la app queda abierta en este celular.";
    $("#btn-passkey").textContent = e.activa ? "Sumar este celular" : "Activar en este celular";
    $("#btn-passkey-borrar").style.display = e.activa ? "" : "none";
  } catch (_) {}
}
$("#btn-passkey").onclick = async () => {
  if (!window.PublicKeyCredential) return toast("Este navegador no permite huella o cara");
  try {
    const r = await post("passkey/reto", {});
    const cred = await navigator.credentials.create({ publicKey: { challenge: desB64u(r.reto), rp: { name: "Mesa de dinero", id: r.rpId },
      user: { id: crypto.getRandomValues(new Uint8Array(16)), name: "mesa", displayName: "Mesa de dinero" },
      pubKeyCredParams: [{ type: "public-key", alg: -7 }, { type: "public-key", alg: -257 }],
      authenticatorSelection: { authenticatorAttachment: "platform", userVerification: "required", residentKey: "preferred" }, timeout: 60000,
      excludeCredentials: r.ids.map((id) => ({ type: "public-key", id: desB64u(id) })) } });
    const spki = cred.response.getPublicKey?.();
    if (!spki) return toast("Este celular no permite registrar la huella desde el navegador");
    await post("passkey/registrar", { id: cred.id, spki: b64u(spki), alg: cred.response.getPublicKeyAlgorithm(),
      clientDataJSON: b64u(cred.response.clientDataJSON), nombre: navigator.userAgent.match(/\(([^;)]+)/)?.[1] || "celular" });
    toast("Listo: desde ahora la app pide tu huella o tu cara"); pintarPasskey();
  } catch (e) { toast(e.name === "InvalidStateError" ? "Este celular ya estaba registrado" : e.name === "NotAllowedError" ? "Cancelado" : "No se pudo: " + e.message); }
};
$("#btn-passkey-borrar").onclick = async () => {
  try { await post("passkey/borrar", {}); toast("Desactivada: ya no pide huella"); pintarPasskey(); } catch (e) { toast("No se pudo: " + e.message); }
};
pintarPasskey();

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
cargar().then(cargarDisponibles); pintarRanking().catch(() => {}); pintarSimulacion();
setInterval(() => { if (!document.hidden && !BLOQUEADA) { cargar(); pintarSimulacion(); } }, 60000);
document.addEventListener("visibilitychange", () => { if (!document.hidden && !BLOQUEADA) cargar(); });


// ---------- 📈 tu plan en cada papel (23/12): cuánto vas, cuánto queda en la alarma, cuánto falta y el gráfico ----------
const GRAF_ABIERTOS = new Set();
function planCartera(tk) {
  const p = (ESTADO.estado?.graficos || {})[tk]?.plan; if (!p) return "";
  const pesos = (v) => (v === null || v === undefined ? "" : `${v < 0 ? "−" : "+"}$${num(Math.abs(v), 0)}`);
  const cel = (t, v, sub) => `<div class="met"><span>${t}</span><b>${v}</b><span>${sub}</span></div>`;
  const nomAl = p.alarma_origen === "mesa" ? "piso de la mesa" : "alarma";
  return `<div class="plan-g">
    ${cel(p.ganancia_pct < 0 ? "Vas perdiendo" : "Vas ganando", pct(p.ganancia_pct, 1), pesos(p.ganancia))}
    ${p.alarma ? cel(`Si vendés en ${p.alarma_origen === "mesa" ? "el piso" : "la alarma"}`, pct(p.en_alarma_pct, 1), pesos(p.en_alarma)) : cel("Alarma", "—", "sin alarma cargada")}
    ${p.objetivo ? cel("Hasta el objetivo", p.a_objetivo_pct > 0 ? pct(p.a_objetivo_pct, 1) : "ya lo pasó", `$${num(p.objetivo)}`) : cel("Objetivo", "—", "sin objetivo")}
    ${p.alarma ? cel(`Hasta ${p.alarma_origen === "mesa" ? "el piso" : "la alarma"}`, p.tocada ? "ya la tocó" : pct(p.a_alarma_pct, 1), `$${num(p.alarma)}`) : ""}</div>
    ${p.alarma_cerca ? `<div class="item-det">⚠️ La ${nomAl === "alarma" ? "alarma" : "salida"} está tan cerca que un día normal la puede tocar.</div>` : ""}
    <details class="plan-det" data-graf-plan="${esc(tk)}" ${GRAF_ABIERTOS.has(tk) ? "open" : ""}><summary>📈 Ver gráfico con mis compras y ventas</summary><div></div></details>`;
}
// el gráfico se dibuja recién al abrirlo; si la pantalla se repinta con la ronda, queda abierto
document.addEventListener("toggle", (ev) => {
  const d = ev.target; if (!d.dataset?.grafPlan || !d.isConnected) return;
  if (!d.open) { GRAF_ABIERTOS.delete(d.dataset.grafPlan); return; }
  GRAF_ABIERTOS.add(d.dataset.grafPlan);
  const caja = d.querySelector("div"); if (!caja.childElementCount) dibujarGrafico(caja, d.dataset.grafPlan, "plan");
}, true);

// ---------- gráfico de velas con soportes, máximos y tu plan (como los análisis técnicos) ----------
let LWC = null;
function cargarLWC() {
  if (LWC) return LWC;
  LWC = new Promise((ok, mal) => { const sc = document.createElement("script");
    sc.src = "https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js";
    sc.onload = () => ok(window.LightweightCharts); sc.onerror = mal; document.head.append(sc); });
  return LWC;
}
async function dibujarGrafico(caja, tk, modo = "tecnico") {
  const g = (ESTADO.estado?.graficos || {})[tk]; if (!g || !caja) return;
  caja.innerHTML = '<p class="tenue">Cargando gráfico…</p>';
  let L; try { L = await cargarLWC(); } catch (_) { caja.innerHTML = '<p class="tenue">No se pudo cargar el gráfico.</p>'; return; }
  const css = getComputedStyle(document.documentElement), col = (v, d) => (css.getPropertyValue(v).trim() || d);
  const esPlan = modo === "plan" && g.plan;
  caja.innerHTML = `${g.plan ? `<div class="graf-modo"><button class="chico ${esPlan ? "prim" : ""}" data-m="plan" aria-pressed="${!!esPlan}">Mi plan</button><button class="chico ${esPlan ? "" : "prim"}" data-m="tecnico" aria-pressed="${!esPlan}">Técnico, un año</button></div>` : ""}<div class="graf" style="height:320px"></div><div class="graf-ley tenue"></div>`;
  caja.querySelectorAll("[data-m]").forEach((b) => b.onclick = () => dibujarGrafico(caja, tk, b.dataset.m));
  const ch = L.createChart(caja.querySelector(".graf"), { autoSize: true, layout: { background: { color: "transparent" }, textColor: col("--tenue", "#888") },
    grid: { vertLines: { visible: false }, horzLines: { color: col("--borde", "#333") } }, rightPriceScale: { borderVisible: false }, timeScale: { borderVisible: false } });
  const velas = ch.addCandlestickSeries({ upColor: col("--verde", "#22c55e"), downColor: col("--rojo", "#ef4444"), borderVisible: false,
    wickUpColor: col("--verde", "#22c55e"), wickDownColor: col("--rojo", "#ef4444") });
  velas.setData(g.velas.map(([t, o, h, l, c]) => ({ time: t, open: o, high: h, low: l, close: c })));
  // promedio de 20 ruedas
  const pm = ch.addLineSeries({ color: col("--azul", "#60a5fa"), lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
  pm.setData(g.velas.slice(19).map((_, i) => ({ time: g.velas[i + 19][0], value: g.velas.slice(i, i + 20).reduce((a, x) => a + x[4], 0) / 20 })));
  const linea = (precio, color, titulo, estilo = 2) => precio && velas.createPriceLine({ price: precio, color, lineWidth: 1, lineStyle: estilo, axisLabelVisible: true, title: titulo });
  if (!esPlan) { linea(g.max_1a, col("--tenue", "#888"), "máx. año", 0); linea(g.min_1a, col("--tenue", "#888"), "mín. año", 0);
  (g.resistencias || []).slice(0, 2).forEach((r) => linea(r.nivel, col("--amar", "#f59e0b"), `techo (${r.toques})`));
  (g.soportes || []).slice(0, 2).forEach((r) => linea(r.nivel, col("--verde", "#22c55e"), `piso (${r.toques})`)); }
  linea(g.compra, col("--azul", "#60a5fa"), "tu compra", 2); linea(g.alarma, col("--amar", "#f59e0b"), g.plan?.alarma_origen === "mesa" ? "piso" : "alarma", 0); linea(g.objetivo, col("--verde", "#22c55e"), "objetivo", 0);
  if (esPlan && g.plan.salida) linea(g.plan.salida, col("--txt", "#ddd"), "tu salida", 1);
  if (g.linea && !esPlan) {  // línea de tendencia prolongada hasta hoy
    const [f1, p1] = g.linea.p1, [f2, p2] = g.linea.p2, idx = (f) => g.velas.findIndex((x) => x[0] === f), i1 = idx(f1), i2 = idx(f2), iu = g.velas.length - 1;
    if (i1 >= 0 && i2 > i1) { const pend = (p2 - p1) / (i2 - i1);
      const tl = ch.addLineSeries({ color: g.linea.tipo === "bajista" ? col("--rojo", "#ef4444") : col("--verde", "#22c55e"), lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false });
      tl.setData([{ time: f1, value: p1 }, { time: g.velas[iu][0], value: p1 + pend * (iu - i1) }]); }
  }
  // compras y ventas en la vela de su día (si ese día no hay vela, en la siguiente; si es de hoy, en la última)
  const velaDe = (f) => g.velas.find((x) => x[0] >= f)?.[0] || g.velas[g.velas.length - 1][0];
  const ops = g.ops || (g.fecha_compra ? [{ f: g.fecha_compra, t: "c" }] : []);
  velas.setMarkers(ops.map((o) => ({ time: velaDe(o.f), position: o.t === "c" ? "belowBar" : "aboveBar", color: o.t === "c" ? col("--verde", "#22c55e") : col("--rojo", "#ef4444"),
    shape: o.t === "c" ? "arrowUp" : "arrowDown", text: o.q ? `${num(o.q, 0)} a ${num(o.p, o.p >= 1000 ? 0 : 2)}` : "compra" })).sort((a, b) => a.time.localeCompare(b.time)));
  if (esPlan) {  // desde un poco antes de la primera operación; las líneas del plan siempre entran en la escala
    const n = g.velas.length, i0 = ops.length ? g.velas.findIndex((x) => x[0] >= ops[0].f) : n - 60;
    ch.timeScale().setVisibleLogicalRange({ from: Math.max(0, Math.min(n - 45, (i0 < 0 ? n : i0) - 8)), to: n + 2 });
    const niv = [g.compra, g.alarma, g.objetivo, g.plan.salida].filter(Boolean);
    velas.applyOptions({ autoscaleInfoProvider: (orig) => { const r = orig(); if (!r) return r;
      return { ...r, priceRange: { minValue: Math.min(r.priceRange.minValue, ...niv), maxValue: Math.max(r.priceRange.maxValue, ...niv) } }; } });
    caja.querySelector(".graf-ley").textContent = "▲ compra · ▼ venta · azul punteada: tu compra · amarilla: alarma de venta · verde: objetivo · curva azul: promedio de 20 ruedas. Precio de la última ronda; ganancias sin comisiones.";
    return;
  }
  ch.timeScale().fitContent();
  caja.querySelector(".graf-ley").innerHTML = `Velas de un año · línea azul: promedio de 20 ruedas · <span style="color:var(--amar)">techos</span> y <span style="color:var(--verde)">pisos</span> donde el precio rebotó (entre paréntesis, cuántas veces)${g.linea ? ` · línea ${g.linea.tipo} punteada` : ""}.`;
}


// ---------- Mesa de Opciones (en papel) ----------
function pintarOpciones() {
  const o = ESTADO.estado?.opciones; const caja = $("#opciones-mesa"); if (!caja) return;
  if (!o || !(o.papeles || []).length) { caja.innerHTML = ""; return; }
  const n = (x, d = 0) => num(x, d);
  const papel = (o.papel || []).slice().reverse();
  const filas = o.papeles.map((p) => {
    const v = p.volatilidad || {};
    const ideas = (p.ideas || []).map((i) => `<div class="agente"><b>${i.aprobada ? "✅" : i.no_operable ? "ℹ️" : "⏸️"} ${esc(i.estrategia)}${i.no_operable ? " · no disponible en Cocos" : ""}</b><span>${esc(i.texto)}${i.aprobada ? "" : `<br><span class="tenue">No ahora: ${esc(i.motivo)}.</span>`}</span></div>`).join("");
    return `<details class="dia-pron"><summary><b>${esc(p.ticker)}</b> <span class="tenue">· ${p.liquidas} de ${p.opciones} opciones líquidas · mesa: ${esc(p.mesa || "—")}</span></summary>
      <p class="tenue"><b>Volatilidad:</b> el mercado cobra ${v.iv_atm ? n(v.iv_atm * 100) + "%" : "—"} anual; el papel se movió ${v.hv20 ? n(v.hv20 * 100) + "%" : "—"} (20 ruedas) y ${v.hv60 ? n(v.hv60 * 100) + "%" : "—"} (60). ${esc(v.lectura || "")}.</p>
      ${ideas || '<p class="tenue">Sin estrategias con sentido para lo que tenés de este papel.</p>'}</details>`;
  }).join("");
  const res = papel.length ? `<h3>En papel</h3><div class="tabla-scroll"><table><tr><th>Fecha</th><th>Estrategia</th><th>Opción</th><th class="n">Entrada</th><th class="n">Ahora</th><th class="n">Resultado</th></tr>
    ${papel.map((x) => `<tr><td>${esc(fecha(x.fecha))}</td><td>${esc(x.estrategia)}<br><span class="tenue">${esc(x.lado)} ${x.contratos}</span></td><td>${esc(x.opcion)}</td><td class="n">${n(x.precio, 2)}</td><td class="n">${x.ahora != null ? n(x.ahora, 2) : "—"}</td>
      <td class="n" style="color:var(--${(x.resultado || 0) >= 0 ? "verde" : "rojo"})">${x.resultado != null ? "$ " + n(x.resultado) : "—"}${x.estado === "vencida" ? "<br><span class='tenue'>vencida</span>" : ""}</td></tr>`).join("")}</table></div>
    <p class="tenue">Resultado total en papel: <b>$ ${n(o.resultado_papel)}</b> (con comisión estimada de 1%).</p>` : '<p class="tenue">Todavía no hay posiciones en papel: la mesa de opciones abre una cuando un experto propone y el comité la aprueba.</p>';
  const t = o.termometro && o.termometro.fecha === o.fecha ? o.termometro : null;
  const termo = t && (t.papeles || []).length ? `<h3>🌡️ Termómetro de opciones <span class="tenue">· lo usan Riesgo (medio tamaño si está ALTO), Colas y el Jefe</span></h3>
    ${t.papeles.map((p) => `<div class="agente"><b>${esc(p.ticker)}${p.nivel === "alto" ? " · ALTO" : p.nivel === "bajo" ? " · bajo" : ""}${p.miedo ? " · MIEDO" : ""}</b><span>${esc(p.termometro)}.<br>
      <span class="tenue">Puts/calls hoy: ${p.put_call != null ? n(p.put_call, 2) : "—"}${p.put_call_normal ? ` (normal ${n(p.put_call_normal, 2)})` : ""} · puts más caros que calls: ${p.sesgo != null ? n(p.sesgo, 1) + " puntos" : "—"}${p.sesgo_normal != null ? ` (normal ${n(p.sesgo_normal, 1)})` : ""} · ${esc(p.lectura_miedo)}.</span></span></div>`).join("")}` : "";
  caja.innerHTML = `<h2>🎯 Mesa de Opciones <span class="hora">· en papel · ${esc(o.hora || "")}</span></h2><div class="card eco">
    <p class="tenue">Expertos solo de opciones: Volatilidad, Lanzador cubierto, Protector, Liquidez y Riesgo. Consultan a la mesa principal por la dirección del papel. Todo en papel hasta que los números demuestren que funciona. 1 contrato = 100 acciones. En Cocos solo se puede comprar calls y puts (perfil agresivo, sin comisión de Cocos).</p>
    ${termo}${filas}${res}</div>`;
}

// ---------- buscador de un renglón (07/12/2026) ----------
// Idea tomada de las terminales "todo con una línea de comando": escribís un ticker o una sección y vas directo.
// Un ticker abre el Debate del papel (precio, supervisor, analistas, memoria); una palabra lleva a su sección.
const SECCIONES = [
  { k: ["hoy", "inicio"], t: "Hoy", v: "propuestas" },
  { k: ["decidir", "para decidir", "pendientes"], t: "Para decidir", v: "propuestas", s: "#titulo-decidir" },
  { k: ["oportunidades", "ops"], t: "Oportunidades confirmadas", v: "propuestas", s: "#titulo-ops" },
  { k: ["mercado", "panel"], t: "Mercado", v: "mercado" },
  { k: ["señales", "senales", "analistas"], t: "Señales de los analistas", v: "mercado", s: "#senales" },
  { k: ["noticias", "mundo"], t: "Noticias del mundo", v: "mercado", s: "#mundo" },
  { k: ["cripto", "bitcoin", "btc"], t: "Cripto", v: "mercado", s: "#cripto" },
  { k: ["dolar", "dólar", "mep", "dolar mep", "comprar dolares"], t: "💵 Dólar MEP más barato", v: "mercado", s: "#dolar-mep" },
  { k: ["ratio", "ratios", "pares", "bandas", "rotar", "canje"], t: "⚖️ Ratios entre pares", v: "mercado", s: "#ratios" },
  { k: ["debate", "asistente", "chat"], t: "Debate", v: "asistente" },
  { k: ["cartera", "tengo", "lo que tengo", "posiciones"], t: "Lo que tengo", v: "lista", s: "#cartera" },
  { k: ["favoritos", "lista", "mi lista"], t: "Mis favoritos", v: "lista" },
  { k: ["cobros", "calendario", "vencimientos"], t: "Calendario de cobros", v: "lista", s: "#cal-vista" },
  { k: ["eventos", "balances"], t: "Eventos de la semana", v: "lista", s: "#cal-vista", extra: "eventos" },
  { k: ["pronosticos", "pronósticos"], t: "¿Se dan los pronósticos?", v: "ranking", s: "#titulo-pronosticos" },
  { k: ["compras grandes", "grandes"], t: "Compras grandes", v: "ranking", s: "#titulo-compras-grandes" },
  { k: ["oficina", "analistas trabajando", "quien trabaja"], t: "🏢 La oficina", v: "oficina" },
  { k: ["resultados", "ranking", "agentes"], t: "Resultados y ranking", v: "ranking" },
  { k: ["aprendizajes", "lecciones"], t: "Aprendizajes", v: "ranking", s: "#aprendizajes" },
  { k: ["avisos", "alertas", "campanita"], t: "Avisos", avisos: true },
  { k: ["ajustes", "configuracion", "configuración"], t: "Ajustes", v: "ajustes" },
];
const sinTilde = (x) => String(x).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
function tickersConocidos() {
  const m = new Map();
  const add = (tk, etiqueta) => { tk = String(tk || "").toUpperCase().trim(); if (!tk) return;
    if (!m.has(tk)) m.set(tk, new Set()); if (etiqueta) m.get(tk).add(etiqueta); };
  (USUARIO.cartera || []).forEach((c) => add(c.ticker, "lo tenés"));
  (USUARIO.lista || []).forEach((c) => add(c.ticker, "en tu lista"));
  document.querySelectorAll("#debates-disp option").forEach((o) => add(o.value, "con debate"));
  Object.keys(PANEL?.titulos || {}).forEach((tk) => add(tk));
  return m;
}
const ORDEN_ETI = ["lo tenés", "en tu lista", "con debate"];
function resultadosBusqueda(q) {
  const qs = sinTilde(q.trim());
  if (!qs) return [...tickersConocidos()].filter(([, e]) => e.has("lo tenés")).map(([tk, e]) => ({ tipo: "tk", tk, e }))
    .concat(SECCIONES.slice(0, 4).map((s) => ({ tipo: "sec", s })));
  const secs = SECCIONES.filter((s) => s.k.some((k) => sinTilde(k).startsWith(qs)) || sinTilde(s.t).includes(qs)).map((s) => ({ tipo: "sec", s }));
  const QU = q.trim().toUpperCase();
  const peso = (tk, e) => (tk === QU ? 0 : tk.startsWith(QU) ? 1 : 2) * 10 + (ORDEN_ETI.findIndex((x) => e.has(x)) + 4) % 4;
  const tks = [...tickersConocidos()].filter(([tk]) => tk.includes(QU))
    .sort((a, b) => peso(...a) - peso(...b) || a[0].localeCompare(b[0])).slice(0, 12).map(([tk, e]) => ({ tipo: "tk", tk, e }));
  const out = tks[0]?.tk === QU ? tks.concat(secs) : secs.concat(tks);
  // un ticker que la mesa no conoce igual se puede abrir: el Debate ofrece pedirlo para la próxima ronda
  if (/^[A-Z0-9.]{2,10}$/.test(QU) && !tks.some((r) => r.tk === QU)) out.push({ tipo: "tk", tk: QU, e: new Set(), nuevo: true });
  return out;
}
let BUSCAR_RES = [], BUSCAR_SEL = 0;
function pintarBusqueda() {
  BUSCAR_RES = resultadosBusqueda($("#buscar-txt").value); BUSCAR_SEL = Math.min(BUSCAR_SEL, Math.max(0, BUSCAR_RES.length - 1));
  $("#buscar-res").innerHTML = BUSCAR_RES.map((r, i) => {
    const cl = `buscar-op${i === BUSCAR_SEL ? " sel" : ""}`;
    if (r.tipo === "sec") return `<button type="button" class="${cl}" data-bi="${i}"><span>${esc(r.s.t)}</span><span class="tenue">sección</span></button>`;
    const t = PANEL?.titulos?.[r.tk], pr = t ? `${num(t[0])} <span class="chip ${t[1] > 0 ? "verde" : t[1] < 0 ? "rojo" : ""}">${pct(t[1])}</span>` : "";
    const eti = r.nuevo ? "pedir debate" : [...r.e].sort((a, b) => ORDEN_ETI.indexOf(a) - ORDEN_ETI.indexOf(b)).join(" · ");
    return `<button type="button" class="${cl}" data-bi="${i}"><span><b>${esc(r.tk)}</b> <span class="tenue">${esc(eti)}</span></span><span>${pr}</span></button>`;
  }).join("") || '<p class="tenue">Nada con eso.</p>';
}
function elegirBusqueda(r) {
  if (!r) return; abrirBuscar(false);
  if (r.tipo === "tk") { abrirDebate(r.tk); return; }
  if (r.s.avisos) { abrirAvisos(true); return; }
  if (r.s.extra === "eventos") document.querySelector('#cal-vista [data-cal="eventos"]')?.click();
  if (r.s.s) irYResaltar(r.s.v, r.s.s); else irA(r.s.v);
}
function abrirBuscar(si = true) {
  $("#buscar-fondo").style.display = si ? "grid" : "none";
  if (!si) return;
  const i = $("#buscar-txt"); i.value = ""; BUSCAR_SEL = 0; pintarBusqueda(); i.focus();
  panel().then(() => { if ($("#buscar-fondo").style.display !== "none") pintarBusqueda(); }).catch(() => {});
}
$("#btn-buscar").addEventListener("click", () => abrirBuscar(true));
$("#buscar-txt").addEventListener("input", () => { BUSCAR_SEL = 0; pintarBusqueda(); });
$("#buscar-txt").addEventListener("keydown", (ev) => {
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault();
    BUSCAR_SEL = (BUSCAR_SEL + (ev.key === "ArrowDown" ? 1 : -1) + BUSCAR_RES.length) % (BUSCAR_RES.length || 1); pintarBusqueda(); }
  else if (ev.key === "Enter") { ev.preventDefault(); elegirBusqueda(BUSCAR_RES[BUSCAR_SEL]); }
  else if (ev.key === "Escape") abrirBuscar(false);
});
$("#buscar-res").addEventListener("click", (ev) => { const b = ev.target.closest("[data-bi]"); if (b) elegirBusqueda(BUSCAR_RES[+b.dataset.bi]); });
$("#buscar-fondo").addEventListener("click", (ev) => { if (ev.target.id === "buscar-fondo") abrirBuscar(false); });
document.addEventListener("keydown", (ev) => {
  const escribiendo = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "");
  if ((ev.key === "/" && !escribiendo) || ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k")) { ev.preventDefault(); abrirBuscar(true); }
});

// ---------- 10/12 (Clau: "¿se puede ver como una oficina cómo trabajan?"): la mesa como una oficina ----------
// Cada analista es un puesto en su sala. Con lo que la app ya tiene (señales de la última ronda, la cuenta del Vigía,
// los pesos del Comité y la revisión de la mañana) se ve quién está trabajando, quién está callado y qué dijo.
const OF_SALAS = [
  { id: "ar", t: "🇦🇷 Sala Argentina", ags: ["acciones", "soberanos", "ons", "pesos_tasas", "economista", "ministro", "macro_dolar", "calificadoras", "hechos_emisor", "anticipador_arg"] },
  { id: "ws", t: "🇺🇸 Sala Wall Street", ags: ["cedears", "wallstreet", "adr", "profesionales", "ganadores", "anticipo", "anticipador", "anticipador_mundo", "cripto"] },
  { id: "graf", t: "📈 Sala de gráficos", ags: ["tecnico", "fuerza_relativa", "volumen_flujo", "panico", "historiador", "oportunidades_corto", "oportunidades_mediano"] },
  { id: "red", t: "📰 Redacción", ags: ["noticias", "mundo"] },
];
const OF_CARA = { acciones: "🧑‍💼", soberanos: "🏛️", ons: "🏢", pesos_tasas: "💵", economista: "👩‍🏫", ministro: "🎙️", macro_dolar: "💱",
  calificadoras: "🏅", hechos_emisor: "📑", anticipador_arg: "🔭", cedears: "🌎", wallstreet: "🗽", adr: "🌙", profesionales: "🧮",
  ganadores: "🏹", anticipo: "⏩", anticipador: "🔮", anticipador_mundo: "🛰️", cripto: "🪙", tecnico: "📐", fuerza_relativa: "🏋️",
  volumen_flujo: "🌊", panico: "😱", historiador: "📜", oportunidades_corto: "⚡", oportunidades_mediano: "🌱", noticias: "📰", mundo: "🗞️",
  comite: "🗳️", riesgo: "🛡️", vigia: "👀", bibliotecario: "📚", colas: "📉", alcista: "🐂", bajista: "🐻", balances: "📊", buffett: "🎩", auditor: "🕵️", entrenador: "🧘" };
// 10/12 (Clau: "¿por qué tan callado?"): los que hablan solo cuando pasa algo dicen cuándo, así el silencio no parece una falla
const OF_CUANDO = {
  noticias: "Está al tanto de todo y todos le consultan: el debate de cada papel, la revisión de la mañana, las alarmas y las compras grandes le piden las noticias del papel. Vota solo cuando un titular nombra a una empresa argentina con algo claro (dividendo, RIGI, inversión, default, renuncia…).",
  mundo: "Está al tanto de todo y todos le consultan: el debate de cada papel, la revisión de la mañana, las alarmas y las compras grandes le piden las noticias del papel. Vota cuando un tema del mundo o una noticia de una empresa mueve precios.",
  oportunidades_corto: "Habla solo cuando aparece una compra de pocos días que Riesgo deja pasar. Puede callar días enteros.",
  oportunidades_mediano: "Habla solo cuando aparece una compra a 1-3 meses que Riesgo deja pasar. Puede callar días enteros.",
  soberanos: "Habla los días en que el riesgo país se mueve fuerte (20 puntos o más).",
  acciones: "Habla cuando una acción se mueve con volumen (1,5 veces lo normal); a la mañana suele callar.",
  adr: "Opina hasta las 13 h, con lo que pasó en Nueva York la noche anterior.",
  calificadoras: "Habla solo cuando una calificadora cambia la nota de un emisor.",
  hechos_emisor: "Habla solo cuando hay un hecho relevante de una empresa (renuncias, defaults, sanciones).",
  panico: "Habla solo en caídas fuertes, cuando hay pánico para comprar barato.",
  ons: "Habla cuando una ON se aparta de su precio o de su tasa normal.",
  anticipador_arg: "Habla solo cuando su modelo ve un papel con chances altas de subir.",
  anticipador_mundo: "Habla solo cuando su modelo ve un papel con chances altas de subir.",
  anticipador: "Habla solo cuando su modelo ve un papel con chances altas de subir.",
  ganadores: "Habla cuando encuentra papeles que vienen ganando fuerte.",
  profesionales: "Habla solo cuando una herramienta que pasó la prueba con historia marca un papel. Las compras de directivos se muestran, pero no votan.",
};
let OF_SEL = null;
const ofHora = (u) => !u ? "" : u.slice(0, 10) === HOY() ? `hoy ${u.slice(11)}` : `el ${fecha(u.slice(0, 10))} ${u.slice(11)}`;

function ofPuestos() {
  const est = ESTADO.estado || {}, vg = est.vigia || {}, va = vg.agentes || {}, mudos = new Set(vg.mudos || []);
  const pesos = est.comite?.pesos || {}, sen = est.senales || [], por = {};
  sen.forEach((s) => (por[s.agente] = por[s.agente] || []).push(s));
  const conocidos = new Set(OF_SALAS.flatMap((x) => x.ags));
  const otros = [...new Set([...Object.keys(va), ...Object.keys(por)])].filter((a) => !conocidos.has(a) && !["comite", "jefe", "riesgo", "combinaciones"].includes(a));
  const salas = OF_SALAS.concat(otros.length ? [{ id: "otros", t: "🪑 Otros puestos", ags: otros }] : []);
  const puesto = (ag) => {
    const ss = (por[ag] || []).slice().sort((a, b) => (b.fuerza || 0) - (a.fuerza || 0)), v = va[ag] || {};
    let est_, txt;
    // 18/12: "hablaron" trae cuántas opiniones dejó cada uno en la ronda (la lista de señales viaja recortada)
    const nh = Math.max(ss.length, (est.hablaron || {})[ag] || 0);
    if (nh) { est_ = "trabaja"; txt = `Opinó de ${nh} papel${nh > 1 ? "es" : ""}`; }
    else if (mudos.has(ag)) { est_ = "mudo"; txt = `Callado hace ${v.sin} rondas: puede haberse caído su fuente`; }
    else if (v.sin) { est_ = "calla"; txt = `En silencio hace ${v.sin} ronda${v.sin > 1 ? "s" : ""}${v.max_sin && v.sin <= v.max_sin ? " (normal en él)" : ""}`; }
    else { est_ = "calla"; txt = "Sin nada para decir en esta ronda"; }
    // 10/12 (Clau: "las noticias lo mismo, todos tienen que consultar ya que está al tanto de todo"): la Redacción
    // no calla, atiende consultas: el debate de cada papel, la revisión de la mañana, las alarmas y las compras grandes
    // le piden las noticias del papel. Si no votó en la ronda, se muestra disponible con lo que tiene leído.
    let lineas;
    if ((ag === "noticias" || ag === "mundo") && est_ !== "trabaja" && est_ !== "mudo") {
      const mu = est.mundo || {};
      est_ = "consulta";
      txt = `Al tanto: ${mu.titulares || 0} titulares leídos${mu.hora ? ` a las ${mu.hora}` : ""}. Todos le consultan`;
      lineas = (mu.empresas || []).map((e) => ({ ticker: e.ticker, dir: e.dir, texto: e.titulares?.[0]?.titulo || "" }))
        .concat((mu.temas || []).map((t) => ({ texto: `${t.nombre}: ${t.explica || ""}` })));
    }
    const p = pesos[ag];
    return { lineas, ag, nombre: nombreAg(ag), cara: OF_CARA[ag] || "🧑‍💻", est: est_, txt, ss, ultima: v.ultima, cuando: OF_CUANDO[ag] || "",
      voto: p ? `voto x${num(p.peso, 1)} · acierta ${p.acierto}%` : "", frase: ss[0]?.texto || lineas?.[0]?.texto || "" };
  };
  return salas.map((x) => ({ ...x, puestos: x.ags.map(puesto) }));
}

function ofManana() {
  const r = ESTADO.manana; if (!r || !(r.papeles || []).length) return null;
  const ps = r.papeles, hoy = r.fecha === HOY();
  const cuando = hoy ? `hoy ${r.hora || "8:15"}` : `el ${fecha(r.fecha)}`;
  const linea = (p, t) => ({ ticker: p.ticker || (p.linea || "").split(/[ :·]/)[0], texto: t });
  const mk = (ag, nombre, xs, vacio) => ({ ag, nombre, cara: OF_CARA[ag], est: hoy && xs.length ? "trabaja" : "calla",
    txt: xs.length ? `Revisó ${xs.length} papel${xs.length > 1 ? "es" : ""} ${cuando}` : vacio, frase: xs[0]?.texto || "", lineas: xs, voto: "" });
  const deb = ps.filter((p) => p.debate);
  return { id: "manana", t: `🌅 Sala de la mañana · ${cuando}`, puestos: [
    mk("alcista", "Alcista", deb.map((p) => linea(p, p.debate.alcista)), "Sin debate hoy"),
    mk("bajista", "Bajista", deb.map((p) => linea(p, p.debate.bajista)), "Sin debate hoy"),
    mk("balances", "Balances", ps.filter((p) => p.balance).map((p) => linea(p, p.balance)), "Sin balances para leer"),
    mk("buffett", "Buffett", ps.filter((p) => p.buffett).map((p) => linea(p, p.buffett)), "Solo mira CEDEARs con historia"),
  ] };
}

function ofReunion() {
  const est = ESTADO.estado || {}, c = est.comite || {}, acta = c.fecha === HOY() ? c.acta || [] : [];
  const ev = est.evaluados || [], vg = est.vigia || {}, mudos = vg.mudos || [], vistos = Object.keys(vg.agentes || {}).length;
  const ok = acta.filter((a) => a.aprobada && a.propuesta);
  return { id: "reunion", t: "🗳️ Sala de reuniones", puestos: [
    { ag: "comite", nombre: "Comité", cara: OF_CARA.comite, est: acta.length ? "trabaja" : "calla",
      txt: acta.length ? `Votó ${acta.length} idea${acta.length > 1 ? "s" : ""} · ${ok.length} para comprar` : "Hoy todavía no votó",
      frase: ok.length ? `Propone ${ok.map((a) => a.ticker).join(", ")}` : acta.length ? "Ninguna pasó todo hoy" : "",
      lineas: acta.map((a) => ({ ticker: a.ticker, texto: `${a.aprobada ? "✔" : "✕"} a favor ${num(a.favor, 1)} · en contra ${num(a.contra, 1)}${a.aprobada ? "" : " · " + (a.motivo || "")}` })), voto: "" },
    { ag: "riesgo", nombre: "Riesgo", cara: OF_CARA.riesgo, est: ev.length ? "trabaja" : "calla",
      txt: ev.length ? `Revisó ${ev.length} plan${ev.length > 1 ? "es" : ""} · ${ev.filter((e) => e.riesgo?.ok).length} pasan` : "Nada llegó a su escritorio",
      frase: "", lineas: ev.map((e) => ({ ticker: e.ticker, texto: `${e.riesgo?.ok ? "Pasa" : "Rechazada"} · entrada ${num(e.plan?.entrada)} · stop ${num(e.plan?.stop)}${(e.riesgo?.motivos || []).length ? " · " + e.riesgo.motivos[0] : ""}` })), voto: "" },
    { ag: "vigia", nombre: "Vigía", cara: OF_CARA.vigia, est: mudos.length ? "mudo" : vistos ? "trabaja" : "calla",
      txt: vistos ? `Mira a ${vistos} analistas${mudos.length ? ` · ${mudos.length} callado${mudos.length > 1 ? "s" : ""} de más` : " · todos en orden"}` : "Arranca a contar con el mercado abierto",
      frase: mudos.length ? `Ojo con ${mudos.map(nombreAg).join(", ")}` : "", lineas: mudos.map((a) => ({ texto: `${nombreAg(a)}: ${(vg.agentes[a] || {}).sin} rondas sin hablar` })), voto: "" },
    ofAuditor(),
    ofColas(),
    ofBibliotecario(),
    ofEntrenador(),
  ] };
}

// 11/12 (Clau: "poné un auditor que esté controlando al supervisor por alguna regla que se le pase"): antes de que te
// llegue una propuesta o un "salir", el auditor vuelve a pasar todas las reglas. Lo que frenó o marcó hoy, acá.
function ofAuditor() {
  const au = (ESTADO.estado || {}).auditor || {}, hs = au.hoy || [], sem = au.semana || {};
  const frenos = hs.filter((h) => h.grave).length;
  const QUIEN = { comite: "Comité", posiciones: "posiciones", supervisor: "supervisor" };
  return { ag: "auditor", nombre: "Auditor", cara: OF_CARA.auditor, est: hs.length ? "trabaja" : "consulta",
    txt: hs.length ? `Hoy frenó ${frenos} y marcó ${hs.length - frenos}` + (sem.total ? ` · ${sem.total} en la semana` : "")
      : `Controla cada propuesta y cada salir: hoy todo cumplió las reglas${sem.total ? ` · ${sem.total} hallazgos en la semana` : ""}`,
    frase: hs[0] ? `${hs[0].grave ? "Frené" : "Marqué"} ${hs[0].ticker}: ${hs[0].texto}` : "",
    lineas: hs.map((h) => ({ ticker: h.ticker, dir: h.grave ? -1 : 0, texto: `${h.grave ? "⛔ Frenó" : "⚠️ Marcó"} (${h.tipo === "salida" ? "salir" : "compra"} del ${QUIEN[h.de] || h.de}${h.hora ? ", " + h.hora : ""}): ${h.texto}` })),
    voto: "",
    cuando: "No opina del mercado: controla al supervisor, al Comité y a la línea de posiciones. Antes de que te llegue una compra o un salir vuelve a pasar todas las reglas (ficha en frío, debate del día, tope por tema, riesgo país, noticias de la empresa, datos de la cartera, largo plazo y hasta recuperar, plazos). Si algo no cumple, lo frena o lo marca, y lo lleva a la reunión de aprendizaje de los viernes." };
}

// 15/12 (Clau: "agregalo en la oficina"): el Analista de Colas (valores extremos). Mira tu cartera y Mi lista en cada
// ronda, va en la ficha en frío de cada papel y el Auditor lo usa. Solo informa: no vota ni frena.
function ofColas() {
  const co = (ESTADO.estado || {}).colas || {}, fs = co.filas || [], hoy = HOY();
  const pc = (x) => `${num(x, 0)}%`, pp = (x) => `${num(x, 1)}%`;
  const col = { rojo: -1, amar: 0, verde: 1 };
  const lineas = fs.map((f) => ({ ticker: f.ticker, dir: col[f.color] ?? 0,
    texto: `${f.de === "cartera" ? "Tu cartera" : "Mi lista"} · en 4 semanas toca -8% ${pc(f.p_toca_menos8_20r)} / +15% ${pc(f.p_toca_mas15_20r)} · ruido 10 ruedas -${pp(f.ruido_10r)} · peor día 1 en 100 -${pp(f.peor_dia_1_en_100)} (normal -${pp(f.peor_dia_segun_normal)}) · tamaño máx ${pp(f.tamano_max_pct_capital)} del capital${f.con_iv ? ` · con la IV de opciones (${pc(f.con_iv.iv_anual)} anual): toca -8% ${pc(f.con_iv.p_toca_menos8_20r)} / +15% ${pc(f.con_iv.p_toca_mas15_20r)}` : ""}` }));
  (PROPS || []).filter((p) => p.fecha === hoy && p.ficha_frio?.colas).forEach((p) => {
    const c = p.ficha_frio.colas;
    lineas.push({ ticker: p.ticker, texto: `Le consultó el Comité: stop -${pp(c.baja_pct)} ${pc(c.p_toca_stop)} vs objetivo +${pp(c.suba_pct)} ${pc(c.p_llega_obj)}${c.stop_en_ruido ? " · stop DENTRO del ruido" : ""}` });
  });
  ((ESTADO.estado || {}).auditor?.hoy || []).filter((h) => String(h.regla || "").startsWith("colas")).forEach((h) =>
    lineas.push({ ticker: h.ticker, texto: `Le consultó el Auditor: ${h.texto}` }));
  const rojos = fs.filter((f) => f.color === "rojo").length;
  const mas = fs.slice().sort((a, b) => b.p_toca_menos8_20r - a.p_toca_menos8_20r)[0];
  return { ag: "colas", nombre: "Colas", cara: OF_CARA.colas, est: fs.length && co.fecha === hoy ? "trabaja" : "consulta",
    txt: fs.length ? `Midió ${fs.length} papel${fs.length > 1 ? "es" : ""}${co.hora ? " a las " + co.hora : ""} · ${rojos} con riesgo alto` : "Disponible: va en la ficha en frío de cada papel y el Auditor lo consulta",
    frase: mas ? `${mas.ticker}: ${mas.lectura}` : "", lineas, voto: "",
    cuando: "Mide las caídas y subas extremas con valores extremos (Pareto generalizada sobre la volatilidad del momento, McNeil y Frey). Probado con 12.697 pronósticos en 438 papeles: cuando dice 27%, pasó 26%. No vota ni frena: informa en la ficha en frío de cada papel, el Auditor lo usa para marcar stops dentro del ruido o cantidades que la cola no aguanta, y acá muestra tu cartera y Mi lista en cada ronda." };
}

// 23/12: el Entrenador mira cómo se opera, no el mercado. Solo informa.
function ofEntrenador() {
  const e = (ESTADO.estado || {}).entrenador || {}, r = e.resumen || {}, av = e.avisos || [], vs = e.ventas || [];
  const sg = (x) => (x > 0 ? "+" : "") + num(x, 1) + "%";
  const hoy = av.filter((x) => x.fecha === HOY()), pe = e.lineas_pendientes || [], np = (e.pendientes || []).filter((x) => x.ruedas > 0).length;
  const lineas = [...pe.map((t) => ({ texto: `🔔 ${t}` })), ...(e.lineas_exposicion || []).map((t) => ({ texto: t })), ...av.map((x) => ({ ticker: x.ticker, texto: `⚠️ ${fecha(x.fecha)}: ${x.texto}` })), ...(r.lineas || []).map((t) => ({ texto: t })),
    ...vs.map((v) => ({ ticker: v.ticker, texto: `Vendida el ${fecha(v.fecha)} a ${num(v.precio)}${v.resultado_pct == null ? "" : ` (${sg(v.resultado_pct)})`}. ` + (v.hoy == null ? "Sin historia para seguirla."
      : `Desde entonces ${sg(v.hoy)} en ${v.ruedas} ruedas` + (v.a20 == null ? "" : ` · a 20 ruedas ${sg(v.a20)}`) + (v.a60 == null ? "" : ` · a 60 ruedas ${sg(v.a60)}`)) }))];
  return { ag: "entrenador", nombre: "Entrenador", cara: OF_CARA.entrenador, est: hoy.length || np ? "trabaja" : "consulta",
    txt: np ? `${np} venta${np > 1 ? "s" : ""} sugerida${np > 1 ? "s" : ""} sin decidir` : hoy.length ? `Hoy marcó ${hoy.length} hábito${hoy.length > 1 ? "s" : ""}` : vs.length ? `Sigue ${vs.length} venta${vs.length > 1 ? "s" : ""} tuya${vs.length > 1 ? "s" : ""}` : "Todavía no hay ventas anotadas",
    frase: (np ? pe[0] : "") || hoy[0]?.texto || (r.lineas || [])[1] || (r.lineas || [])[0] || "", lineas, voto: "",
    cuando: "No opina del mercado: mira cómo operás. Te recuerda si la mesa dice vender y no decidiste. Sigue cada venta 20 y 60 ruedas para ver si convino, y marca si bajás una alarma, promediás a la baja, vendés antes de una semana o perdés más de 8%. Juzga de a 20 operaciones. No vota ni frena; en el debate de cada papel aporta tu conducta, no una opinión del papel." };
}

// 10/12 (Clau: "no veo al bibliotecario dando soporte ante las dudas, es el teórico que todos pueden consultar"):
// las consultas que le hicieron hoy (lo que dicen los libros probados en cada propuesta, Buffett en la revisión de la
// mañana) y la lección de la semana.
function ofBibliotecario() {
  const hoy = HOY(), lineas = [];
  (PROPS || []).filter((p) => p.fecha === hoy && (p.libros || []).length)
    .forEach((p) => p.libros.forEach((l) => lineas.push({ ticker: p.ticker, texto: `Le consultó el Comité: ${l}` })));
  const m = ESTADO.manana;
  if (m && m.fecha === hoy) (m.papeles || []).filter((p) => p.buffett).forEach((p) => lineas.push({ ticker: p.ticker, texto: `Le consultó la revisión de la mañana: ${p.buffett}` }));
  const lec = (ESTADO.informe?.secciones || []).find((x) => /lecci[oó]n de la semana/i.test(x.titulo || ""));
  const idea = (lec?.lineas || []).find((l) => /^La idea:/.test(l));
  const consultas = new Set(lineas.map((l) => l.ticker)).size;
  if (lec) lineas.push({ texto: `${lec.titulo.replace(/^📚\s*/, "")}. ${(lec.lineas || []).join(" ")}` });
  return { ag: "bibliotecario", nombre: "Bibliotecario", cara: OF_CARA.bibliotecario, est: consultas ? "trabaja" : "consulta",
    txt: consultas ? `Respondió consultas sobre ${consultas} papel${consultas > 1 ? "es" : ""} hoy` : "Disponible: lo consultan en cada propuesta y en la revisión de la mañana",
    frase: idea ? idea.replace(/^La idea:\s*/, "") : lineas[0]?.texto || "", lineas, voto: "",
    cuando: "Es el teórico de la mesa: no vota, todos le consultan. Responde con lo que dicen los libros que pasaron la prueba con historia (Graham, Marks, Kostolany, Lynch, Buffett, Bogle…) y cada viernes deja la lección de la semana." };
}

function pintarOficina() {
  const box = $("#oficina"); if (!box) return;
  const est = ESTADO.estado || {};
  const abierto = mercadoAbierto() && est.fecha === HOY();
  const salas = [ofReunion(), ...ofPuestos(), ofManana()].filter(Boolean);
  const todos = salas.flatMap((s) => s.puestos.filter((p) => !["alcista", "bajista", "balances", "buffett", "comite", "riesgo", "vigia", "bibliotecario", "auditor", "colas", "entrenador"].includes(p.ag)));
  const n = (e) => todos.filter((p) => p.est === e).length;
  const ESTxt = { trabaja: "trabajando", calla: "callado", mudo: "callado de más", consulta: "atiende consultas" };
  const escritorio = (p, sala) => `<button type="button" class="of-puesto of-${p.est}${OF_SEL === sala + "/" + p.ag ? " sel" : ""}${abierto ? "" : " noche"}" data-of="${esc(sala + "/" + p.ag)}">
      <span class="of-cara">${p.cara}${p.est === "trabaja" && abierto ? '<i class="of-tipea"><b></b><b></b><b></b></i>' : ""}</span>
      <span class="of-nom">${esc(p.nombre)}</span>
      <span class="of-luz" title="${ESTxt[p.est]}"></span>
      <span class="of-txt">${esc(p.txt)}</span>
      ${!p.frase && p.cuando && p.est === "calla" ? `<span class="of-cuando">💡 ${esc(p.cuando.split(". ")[0].replace(/\.$/, ""))}</span>` : ""}
      ${p.frase ? `<span class="of-globo">“${esc(p.frase.length > 90 ? p.frase.slice(0, 88) + "…" : p.frase)}”</span>` : ""}</button>`;
  const detalle = (p) => {
    const ls = (p.lineas && p.lineas.length ? p.lineas : null) || (p.ss || []).map((s) => ({ ticker: s.ticker, texto: s.texto, dir: s.direccion }));
    return `<div class="card of-detalle"><div class="fila"><b>${p.cara} ${esc(p.nombre)}</b><button class="chico" data-of-cerrar>Cerrar</button></div>
      <p class="tenue">${esc(p.txt)}${p.voto ? " · " + esc(p.voto) : ""}${p.ultima && p.est !== "trabaja" ? ` · habló por última vez ${esc(ofHora(p.ultima))}` : ""}</p>
      ${ls.length ? ls.slice(0, 30).map((l) => `<div class="agente">${l.ticker ? `<b class="link" data-abrir-debate="${esc(l.ticker)}">${l.dir > 0 ? "▲ " : l.dir < 0 ? "▼ " : ""}${esc(l.ticker)}</b>` : ""}<span>${esc(l.texto)}</span></div>`).join("")
        : '<p class="tenue">En esta ronda no dejó nada escrito.</p>'}
      ${p.cuando ? `<p class="tenue">💡 ${esc(p.cuando)}</p>` : ""}</div>`;
  };
  const ent = $("#ir-oficina");
  if (ent) ent.innerHTML = `<span class="of-entrada-ic">🏢</span><span><b>La oficina</b><br><span class="tenue">${n("trabaja")} trabajando · ${n("calla")} callados${n("mudo") ? ` · <b style="color:var(--rojo)">${n("mudo")} callado${n("mudo") > 1 ? "s" : ""} de más</b>` : ""}</span></span><span class="of-entrada-ir">Ver cómo trabajan ›</span>`;
  box.innerHTML = `<div class="of-cab card"><div class="fila"><b>🏢 La oficina</b><span class="chip ${abierto ? "verde" : ""}">${abierto ? "● Abierta" : "🌙 Cerrada"}</span></div>
      <p class="tenue">${est.fecha ? `${abierto ? "Última ronda" : "Así quedó en la ronda"} de las <b>${esc(est.hora)}</b>${est.fecha === HOY() ? "" : ` del ${esc(fecha(est.fecha))}`}` : "Todavía no corrió ninguna ronda"}
        · <b style="color:var(--verde)">${n("trabaja")}</b> trabajando · ${n("calla")} callados${n("mudo") ? ` · <b style="color:var(--rojo)">${n("mudo")} callado${n("mudo") > 1 ? "s" : ""} de más</b>` : ""}</p>
      ${est.parte?.texto ? `<p style="margin:6px 0 0">📣 ${esc(est.parte.texto)}</p>` : ""}
      <p class="tenue" style="margin-top:6px">Tocá un puesto para ver todo lo que dijo. 🟢 opinó en la última ronda · 🔵 atiende consultas de todos (Redacción, Bibliotecario, Colas y Entrenador) o controla sin hallazgos (Auditor) · ⚪ callado (muchos hablan solo cuando pasa algo) · 🔴 el Vigía cree que se le cayó una fuente.</p></div>
    ${salas.map((s) => {
      const sel = s.puestos.find((p) => OF_SEL === s.id + "/" + p.ag);
      const activos = s.puestos.filter((p) => p.est === "trabaja").length;
      return `<div class="of-sala"><div class="of-sala-t"><b>${esc(s.t)}</b><span class="tenue">${activos}/${s.puestos.length} con algo para decir</span></div>
        <div class="of-piso">${s.puestos.map((p) => escritorio(p, s.id)).join("")}</div>${sel ? detalle(sel) : ""}</div>`;
    }).join("")}`;
}
$("#ir-oficina").addEventListener("click", () => { irA("oficina"); pintarOficina(); });
$("#oficina").addEventListener("click", (ev) => {
  if (ev.target.closest("[data-of-cerrar]")) { OF_SEL = null; pintarOficina(); return; }
  const b = ev.target.closest("[data-of]"); if (!b) return;
  OF_SEL = OF_SEL === b.dataset.of ? null : b.dataset.of; pintarOficina();
  if (OF_SEL) document.querySelector(".of-detalle")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
});
