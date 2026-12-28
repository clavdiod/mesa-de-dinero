"""28/12/2026 (Clau: "fijate por qué no propuso compras"). SOLO LECTURA, sin IOL. Nada de la cartera (logs públicos)."""
import json
from collections import Counter
from datetime import timedelta

from mesa.agentes import comite, panico_historia as PH, posiciones as POS
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto
from mesa.nucleo.reloj import ahora


def no(*_, **__):
    raise RuntimeError("solo lectura")


def p(t, d):
    print("@@" + t + " " + json.dumps(d, ensure_ascii=False, default=str))


a = almacen_por_defecto(); a.put = no
if isinstance(a, AlmacenWorker): a.s.put = a.s.post = a.s.delete = no
hoy = ahora().date(); h = hoy.isoformat(); desde = (hoy - timedelta(days=30)).isoformat()
e = a.get("ui/estado") or {}
p("ronda", {"hora": e.get("hora"), "clima": e.get("clima"), "sin_rondas": [(x, y) for x, y in zip(*(lambda z: (z, z[1:]))(sorted({q.get("hora") for q in e.get("partes") or [] if q.get("hora") and q.get("fecha", h) == h}))) if (int(y[:2]) * 60 + int(y[3:])) - (int(x[:2]) * 60 + int(x[3:])) > 15],
            "frenos": {k: bool(v) for k, v in (e.get("protecciones") or {}).items()}, "capital_cargado": bool((a.get("usuario/capital") or {}).get("monto_ars")), "posiciones_habilitadas_hoy": a.get("avisos/cartera_hoy") == h})
ps = a.get("registro/propuestas") or []
p("propuestas_por_dia", dict(sorted(Counter(f"{x['fecha']} {x.get('linea') or 'comite'}" for x in ps if x["fecha"] >= desde).items())))
lib, st = a.get("pronosticos/libreta") or [], a.get("ranking/stats") or {}
w = comite.pesos_vivos(lib, st, hoy)
p("pesos", {k: (w.get(k) or {"peso": 1.0, "sin_datos": True}) for k in sorted(comite.PROPONEN)})
d = {k: v for k, v in (a.get("ui/debates") or {}).items() if v.get("fecha") == h}
F = [(k, v) for k, v in d.items() if v.get("grupo") in ("cedears", "acciones")]
p("debates", {"papeles": len(d), "veredictos": Counter((v.get("supervisor") or {}).get("veredicto") for v in d.values()), "puntaje_0.6_o_mas": {k: [v["puntaje"], v["grupo"], [s["agente"] for s in v["favor"]]] for k, v in F if v["puntaje"] >= .6},
              "mejores": [(k, v["puntaje"]) for k, v in sorted(F, key=lambda x: -x[1]["puntaje"])[:6]]})
s = [x for x in e.get("senales") or [] if x.get("direccion", 0) > 0]
p("senales_a_favor", Counter(x["agente"] for x in s))
al = e.get("anticipo_listas") or {}
from mesa.agentes import anticipadores as AN
for ag, (clave, nom) in AN.AGENTES.items():
    l = a.get(clave) or {}; p("anticipador", {"cual": ag, "activo": l.get("activo"), "fecha": l.get("fecha"), "marcados": len(l.get("lista") or [])})
c = a.get(POS.CLAVE_CAND) or {}; k = a.get(POS.CLAVE_KOST) or {}
p("candidatas_posicion", {"hora": c.get("hora"), "fecha": c.get("fecha"), "lista": [(x["ticker"], x["tipo"], x.get("r20")) for x in c.get("lista") or []], "panicos_calculados": k.get("fecha"), "panicos": len(k.get("lista") or [])})
g = a.get(PH.CLAVE); p("historia_panicos", {"hay": bool(g), "vigente": bool(g and PH.edad_ok(g, hoy)), "fecha": (g or {}).get("fecha")})
for tk in [x["ticker"] for x in c.get("lista") or []]:
    v = d.get(tk) or {}
    p("candidata", {"ticker": tk, "puntaje": v.get("puntaje"), "supervisor": (v.get("supervisor") or {}).get("titulo"), "favor": [(x["agente"], x["fuerza"], x["texto"][:160]) for x in v.get("favor") or []], "contra": [(x["agente"], x["fuerza"], x["texto"][:220]) for x in v.get("contra") or []]})
    try:
        j = PH.juzgar(tk, next(x["tipo"] for x in c["lista"] if x["ticker"] == tk), "cedears", hoy, a); p("historia_dice", {"ticker": tk, "ok": j["ok"], "motivo": j["motivo"], "grupo": j["grupo"], "frase": j["frase"]})
    except Exception as ex: p("historia_dice", {"ticker": tk, "error": f"{type(ex).__name__}: {ex}"[:200]})
cg = a.get("papel/compras_grandes") or []; cg = cg if isinstance(cg, list) else cg.get("lista") or list(cg.values())
p("compras_grandes", [{q: str(x.get(q))[:260] for q in ("fecha", "hora", "ticker", "entrar", "motivos")} for x in cg if isinstance(x, dict) and str(x.get("fecha")) >= "2026-12-18"])
hc = ((e.get("comite") or {}).get("historial") or {})
p("comite_por_dia", {f: [(x["ticker"], x["aprobada"], str(x.get("motivo"))[:120]) for x in v] for f, v in hc.items() if f >= "2026-12-15"})
