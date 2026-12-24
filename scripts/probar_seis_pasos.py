"""Prueba de los 6 pasos con datos reales. Solo lectura: no guarda nada, no usa IOL ni datos personales."""
from mesa.agentes import seis_pasos as sp
from mesa.nucleo.reloj import ahora

hoy = ahora().date()
s = sp.bajar(hoy)
for k in sp.FRED:
    print("DATO", k, len(s.get(k) or {}), sp._ult(s.get(k), hoy))
t = sp.bajar(hoy, lambda u: (_ for _ in ()).throw(OSError()) if "fred" in u else sp._texto(u))
print("RESPALDO", {k: sp._ult(v, hoy) for k, v in t.items()})
r = sp.correr(hoy)
print("RESUMEN", r["resumen"])
for p in r["pasos"]:
    print("PASO", p["n"], p["nombre"], "|", p["color"] or "-", "|", p["titulo"], "|", p["texto"], "|", p["fecha"])
