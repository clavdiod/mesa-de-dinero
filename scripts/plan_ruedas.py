"""26/12: PLAN de reparación de ruedas corridas y faltantes (12/11 al 24/12). NO escribe nada y no usa IOL.
Fuente: velas oficiales de BYMA, en la escala de lo guardado. Los logs son públicos: solo precios y volúmenes de mercado.
FIX = pisar o agregar; BORRAR = rueda sin volumen que en BYMA no operó (dato falso); SIN = no se pudo comprobar, queda igual."""
import json
import time
from datetime import date, timedelta

from mesa.datos import byma
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import es_dia_habil

DESDE, HASTA = date(2026, 11, 12), date(2026, 12, 24)
CAMPOS = ("apertura", "maximo", "minimo", "cierre", "volumen")
a = almacen_por_defecto()
habiles = [d.isoformat() for d in (DESDE + timedelta(days=i) for i in range((HASTA - DESDE).days + 1)) if es_dia_habil(d, a)]
for tk in sorted(a.get("cache/indice") or {}):
    velas = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    fu = {v.get("fuente") for v in velas}
    g = "cedears" if "eeuu_x_ccl" in fu else "renta_fija" if "mae" in fu else "otros"
    por = {v["fecha"]: v for v in velas}
    vivo = next((v["fecha"] for v in velas if v.get("volumen") and v["fecha"] >= "2026-10-20"), None)
    if not vivo:
        print(f"SINVIVAS {tk} {g}")
        continue
    malas = [f for f in habiles if f in por and f > vivo and not por[f].get("volumen")]
    faltan = [f for f in habiles if f not in por and f > vivo]
    if not malas and not faltan:
        continue
    crudas = byma.historial(tk, DESDE - timedelta(days=20), HASTA)
    time.sleep(0.15)
    buenas = byma.en_escala(crudas, velas)
    print(f"FUENTE {tk} {g} byma {len(crudas)} usables {len(buenas)} malas {len(malas)} faltan {len(faltan)}")
    for f in malas + faltan:
        x, viejo = buenas.get(f), por.get(f)
        base = {"t": tk, "g": g, "f": f, "de": [viejo.get(c) for c in CAMPOS] if viejo else None}
        sig = next((h for h in habiles if h > f), None)
        cruda = next((r for r in crudas if r["fecha"] == f and r.get("volumen")), None)
        if not x and cruda and sig in malas and por[sig].get("apertura"):
            x = {**{c: por[sig][c] for c in CAMPOS}, "volumen": cruda["volumen"]}  # la rueda corrida siguiente tiene justo este día
            print("CADENA", tk, f)
        if x and x.get("volumen"):
            print("FIX|" + json.dumps({**base, "a": [x[c] for c in CAMPOS]}))
        elif viejo and len(buenas) >= 5 and not any(r["fecha"] == f and r.get("volumen") for r in crudas):
            print("BORRAR|" + json.dumps(base))
        else:
            print("SIN|" + json.dumps(base))
    for f in habiles:  # control: ruedas sanas contra BYMA
        if f in por and f in buenas and por[f].get("volumen"):
            print("CTRL", tk, f, por[f]["cierre"], buenas[f]["cierre"])
