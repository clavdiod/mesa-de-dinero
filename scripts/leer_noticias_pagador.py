"""Solo lectura: prueba las noticias reales sobre la lista guardada. No guarda nada ni imprime la cartera."""
import json, time
from mesa.agentes import noticias_pagador as np
from mesa.datos.gratis import buscar_noticias
from mesa.nucleo.almacen import almacen_por_defecto
r = almacen_por_defecto().get("renta_fija/propuestas") or {}
crudo = {}
def b(q):
    crudo[q] = buscar_noticias(f"{q} when:{np.DIAS}d", horas=np.DIAS * 24, max_items=60)
    return crudo[q]
t = time.time(); np.agregar(r, b)
print("NOTI seg", round(time.time() - t, 1))
for g in ("ons", "pesos"):
    for x in r.get(g) or []:
        n = x.get("noticias")
        print("NOTI", g, x["ticker"], n and (n["revisado"], n["n"], n["grave"]))
        for s in (n or {}).get("serias", []):
            print("NOTI     ", s["fecha"], "|", s["motivo"], "|", s["titulo"])
for q, l in crudo.items():
    print("NOTI crudo", q, len(l))
    for n in l[:14]:
        print("NOTI      -", (n["fecha"] or "")[:10], n["titulo"][:130])
