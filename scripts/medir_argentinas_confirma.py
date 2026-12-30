"""29/12/2026: qué propuestas de acciones argentinas habrían cambiado con claude/argentinas-esceptico. SOLO LECTURA, sin IOL. Sin tickers ni cartera (logs públicos)."""
import json
from collections import Counter

from mesa.agentes import comite, riesgo
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto


def no(*_, **__):
    raise RuntimeError("solo lectura")


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
r, fechas, caen, quedan = Counter(), [], [], []
pan = (a.get("ui/panel") or {}).get("titulos") or {}
for p in a.get("registro/propuestas") or []:
    if p.get("linea") == "posicion" or not p.get("senales"):
        r["posicion_o_sin_votos"] += 1
        continue
    x = pan.get(p["ticker"]) or []
    g = p.get("grupo") or (x[4] if len(x) > 4 else None)
    r[f"comite_{g}"] += 1
    if g != "acciones":
        continue
    fechas.append(p["fecha"])
    r["origen " + str(p.get("principal"))] += 1
    w = {v["agente"]: {"peso": v["peso"]} for v in (p.get("comite") or {}).get("votos") or []}
    largo = [s["agente"] for s in p["senales"] if s.get("direccion", 0) > 0 and riesgo.plazo_de(s["agente"]) >= riesgo.MIN_RUEDAS_PROPUESTA]
    r["con Anticipador ARG a favor"] += "anticipador_arg" in largo
    antes = comite.votar({**p, "grupo": None}, w)["aprobada"] and any(comite.puede_proponer(z, None) for z in largo)
    desp = comite.votar({**p, "grupo": g}, w)["aprobada"] and any(comite.puede_proponer(z, g) for z in largo)
    r[f"antes={antes} despues={desp}"] += 1
    if antes:
        (quedan if desp else caen).append((p.get("seguimiento") or {}).get("r_neto"))
f = lambda xs: {"n": len(xs), "cerradas": len(y := [v for v in xs if v is not None]), "r_neto_prom": round(sum(y) / len(y), 2) if y else None}
print("@@ " + json.dumps({"desde": min(fechas, default=None), "hasta": max(fechas, default=None), **r, "se_caen": f(caen), "quedan": f(quedan)}, ensure_ascii=False))
