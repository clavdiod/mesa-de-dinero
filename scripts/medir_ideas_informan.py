"""26/12/2026: qué propuestas recientes habrían cambiado con claude/ideas-solo-informan. SOLO LECTURA, sin IOL. Sin tickers ni cartera (logs públicos)."""
import json
from collections import Counter

import numpy as np

from mesa.agentes import comite, riesgo
from mesa.agentes.oportunidades import SOLO_INFORMAN
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto


def no(*_, **__):
    raise RuntimeError("solo lectura")


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
es = lambda s: str(s.get("agente", "")).startswith("oportunidades_") and ((s.get("datos") or {}).get("setup") in SOLO_INFORMAN or str(s.get("texto", "")).startswith(tuple(SOLO_INFORMAN)))
r = Counter()
res = {"quedan": [], "se_caen": []}
fechas = []
for p in a.get("registro/propuestas") or []:
    if not p.get("senales"):
        r["sin_detalle_de_votos"] += 1
        continue
    r["con_detalle"] += 1
    fechas.append(p["fecha"])
    r["origina_oportunidades: " + str(p.get("principal") or p.get("linea"))] += str(p.get("principal", "")).startswith("oportunidades_")
    if not any(es(s) and s.get("direccion") for s in p["senales"]):
        r["sin_voto_de_las_tres"] += 1
        res["quedan"].append(p)
        continue
    r["con_voto_de_las_tres"] += 1
    resto = [s for s in p["senales"] if not es(s)]
    w = {v["agente"]: {"peso": v["peso"]} for v in (p.get("comite") or {}).get("votos") or []}
    antes, desp = comite.votar(p, w), comite.votar({**p, "senales": resto}, w)
    puede = any(s.get("direccion", 0) > 0 and s["agente"] in comite.PROPONEN and riesgo.plazo_de(s["agente"]) >= riesgo.MIN_RUEDAS_PROPUESTA for s in resto)
    r[f"votacion antes={antes['aprobada']} despues={desp['aprobada'] and puede}"] += 1
    res["quedan" if desp["aprobada"] and puede else "se_caen"].append(p)
f = lambda ps: {"n": len(ps), "cerradas": len(x := [q["seguimiento"]["r_neto"] for q in ps if "r_neto" in (q.get("seguimiento") or {})]), "r_neto_prom": round(float(np.mean(x)), 2) if x else None,
                "estados": Counter((q.get("seguimiento") or {}).get("estado") for q in ps)}
print("@@propuestas " + json.dumps({"desde": min(fechas, default=None), "hasta": max(fechas, default=None), **r, **{k: f(v) for k, v in res.items()}}, ensure_ascii=False))
sim = [p for p in a.get("sim/posiciones") or [] if p.get("aprobada") and p.get("origen") != "jefe"]
g = lambda ps: {"cerradas": len(x := [q["ganancia_pct"] for q in ps if q["estado"] in ("objetivo", "stop", "plazo") and q.get("ganancia_pct") is not None]), "prom": round(float(np.mean(x)), 2) if x else None,
                "ganan": sum(v > 0 for v in x), "abiertas": len(y := [q["ganancia_pct_actual"] for q in ps if q["estado"] == "abierta" and q.get("ganancia_pct_actual") is not None]), "abiertas_prom": round(float(np.mean(y)), 2) if y else None}
print("@@oportunidades_aprobadas " + json.dumps({"dejarian_de_mostrarse": g([p for p in sim if p["setup"] in SOLO_INFORMAN]), "seguirian": g([p for p in sim if p["setup"] not in SOLO_INFORMAN]),
                                                "por_idea": {s: g([p for p in sim if p["setup"] == s]) for s in sorted({p["setup"] for p in sim})}}, ensure_ascii=False))
