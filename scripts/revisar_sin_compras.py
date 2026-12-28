"""28/12/2026: segunda parte del control. SOLO LECTURA, sin IOL. Nada de la cartera (logs públicos)."""
import json
from mesa.agentes import panico_historia as PH
from mesa.datos import gratis
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto
from mesa.nucleo.reloj import ahora


def no(*_, **__):
    raise RuntimeError("solo lectura")


def p(t, d):
    print("@@" + t + " " + json.dumps(d, ensure_ascii=False, default=str))


a = almacen_por_defecto(); a.put = no
if isinstance(a, AlmacenWorker): a.s.put = a.s.post = a.s.delete = no
hoy = ahora().date()
c = a.get("cripto/datos") or {}
p("cripto_guardado", {k: (v if not isinstance(v, (list, dict)) else (v[-3:] if isinstance(v, list) else {q: (z if not isinstance(z, (list, dict)) else f"{type(z).__name__} {len(z)}") for q, z in v.items()})) for k, v in c.items()})
b = c.get("btc")
if isinstance(b, dict): p("btc_claves", {k: str(v)[-260:] for k, v in list(b.items())[-6:]})
if isinstance(b, list): p("btc_lista", [b[-1], b[-31] if len(b) > 31 else None])
for t in ("BTC-USD", "IBIT", "MSTR", "AI"):
    v = gratis.yahoo_ohlcv(t, "6mo"); n = 31 if t == "BTC-USD" else 21
    p("yahoo", {"t": t, "ultimas": [(x["fecha"], x["c"]) for x in v[-3:]], "hace": (v[-n]["fecha"], v[-n]["c"]), "cambio_pct": round((v[-1]["c"] / v[-n]["c"] - 1) * 100, 1)})
kw = a.get("posiciones/kostolany") or {}
p("panicos", kw)
from mesa.agentes.fundamentos import de
for t in ("IBIT", "MSTR", "AI"):
    f = de(a, t) or {}; p("fundamentos", {"t": t, **{k: f.get(k) for k in ("eps_12m", "nombre", "fecha", "per", "actualizado")}})
    r = PH.rasgos_hoy(t, "panico", "cedears", hoy, a); p("rasgos", {"t": t, "r": r})
d = a.get("ui/debates") or {}
for t in ("TRAN", "CGPA2", "AUSO", "SAMI"):
    v = d.get(t) or {}; p("debate", {"t": t, "hora": v.get("hora"), "puntaje": v.get("puntaje"), "sup": (v.get("supervisor") or {}).get("titulo"), "plan": v.get("plan"), "riesgo": v.get("riesgo"), "favor": [(x["agente"], x["fuerza"]) for x in v.get("favor") or []], "contra": [(x["agente"], x["fuerza"]) for x in v.get("contra") or []]})
