"""Prueba de los 6 pasos con datos reales. Solo lectura: no guarda nada, no usa IOL ni datos personales."""
from mesa.agentes import seis_pasos as sp
from mesa.nucleo.reloj import ahora

hoy = ahora().date()
s = sp.bajar(hoy)
for k, v in s.items():
    print("DATO", k, len(v), sp._ult(v, hoy))
r = sp.correr(hoy)
print("RESUMEN", r["resumen"])
for p in r["pasos"]:
    print("PASO", p["n"], p["nombre"], "|", p["color"] or "-", "|", p["titulo"], "|", p["texto"], "|", p["fecha"])
