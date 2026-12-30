"""30/12/2026 (Clau): lo que la mesa ya tiene anotado, contado de forma honesta. SOLO LECTURA (escritura bloqueada), sin IOL ni IA.
Los logs son públicos: solo totales por analista y del papel; nada de la cartera ni papeles con nombre."""
import json
from collections import defaultdict
from datetime import date

from mesa.agentes import comite
from mesa.datos.cache import CacheHistorico
from mesa.nucleo import simulacion as S
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto


def no(*_, **__):
    raise RuntimeError("solo lectura")


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
di = lambda k, x: print("@@" + k + " " + json.dumps(x, ensure_ascii=False, default=float), flush=True)

# 1) cuántas ventanas de dos semanas hay detrás de cada peso
stats, lib = a.get("ranking/stats") or {}, a.get("pronosticos/libreta") or []
out = {}
for ag, w in comite.pesos_vivos(lib, stats, date(2026, 12, 30)).items():
    d = stats.get(ag) or {}
    fs = list((d.get("dias10") or {})) if w["fuente"].startswith("señales") else sorted({x["fecha"] for x in lib if x.get("origen") == ag and x.get("estado") in ("se_dio", "fallo", "no_se_dio")
                                                                                       and not x.get("observacion") and x["vence"] < "2026-12-30"})
    out[ag] = {"peso": w["peso"], "acierto": w["acierto"], "casos": w["casos"], "fuente": w["fuente"][:11], "dias": len(fs),
               "ventanas": len({(date.fromisoformat(f[:10]).toordinal() - 1) // 14 for f in fs})}
di("pesos", out)
di("menos_de_4_ventanas_y_peso_distinto_de_1", {k: v for k, v in out.items() if v["ventanas"] < 4 and v["peso"] != 1})

# 2) la simulación en papel, con la apertura del día de la venta y las límites que solo se tocaron
pos, cache = a.get("sim/posiciones") or [], CacheHistorico(a)
cer = [p for p in pos if p["estado"] in ("stop", "objetivo", "plazo") and p.get("grupo") in ("acciones", "cedears")]
velas = {tk: {v["fecha"]: v for v in cache.velas(tk)} for tk in {p["ticker"] for p in cer}}
g, por = defaultdict(lambda: [0, 0, 0.0, 0.0]), defaultdict(lambda: [0, 0.0, 0.0])
sin = tocadas = limites = 0
for p in cer:
    v = velas[p["ticker"]].get(p["fecha_cierre"]) or {}
    o, x = v.get("apertura"), p["salida"]
    if not o or not v.get("minimo") or not v["minimo"] * .999 <= o <= v["maximo"] * 1.001:
        sin += 1; continue
    if p["fecha_cierre"] > (p.get("fecha_entrada") or p["fecha"]):
        if p["estado"] == "stop" and o < x: x = o
        if p["estado"] == "objetivo" and o > x: x = o
    if p["origen"] == "jefe":
        limites += 1; e = velas[p["ticker"]].get(p.get("fecha_entrada")) or {}
        tocadas += bool(e.get("minimo") and e["minimo"] > p["entrada"] * .998)
    n = S._resultado(p, x)
    if abs(n["ganancia_pct"]) > 60 or abs(p["ganancia_pct"]) > 60: sin += 1; continue
    k = g[(p["grupo"], p["estado"])]; k[0] += 1; k[1] += x != p["salida"]; k[2] += p["ganancia_pct"]; k[3] += n["ganancia_pct"]
    for ag in p.get("agentes", []):
        q = por[ag]; q[0] += 1; q[1] += p["ganancia"]; q[2] += n["ganancia"]
di("simulacion", {f"{a_} {b}": {"cerradas": k[0], "con_salto": k[1], "prom_mesa": round(k[2] / k[0], 2), "prom_honesta": round(k[3] / k[0], 2)} for (a_, b), k in g.items()})
di("analistas", {"con_10_o_mas": sum(q[0] >= 10 for q in por.values()), "pasan_de_ganar_a_perder": [k for k, q in por.items() if q[0] >= 10 and q[1] >= 0 > q[2]],
                 "pasan_de_perder_a_ganar": [k for k, q in por.items() if q[0] >= 10 and q[1] < 0 <= q[2]]})
di("resto", {"sin_vela_confiable": sin, "limites_del_comite_cerradas": limites, "que_solo_se_tocaron": tocadas})
