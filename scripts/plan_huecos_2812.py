"""28/12: PLAN de los huecos que quedaron (12/11 al 24/12). NO escribe, sin IOL. FIX = se agrega; DUDA = operó, pero el corte de
dividendo cae en el hueco; NOOP = no operó ese día (no falta nada)."""
import json
import time
from datetime import date, timedelta
from mesa.datos import byma
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import es_dia_habil
C = ("apertura", "maximo", "minimo", "cierre", "volumen")
a = almacen_por_defecto()
H = [d.isoformat() for d in (date(2026, 11, 12) + timedelta(days=i) for i in range(43)) if es_dia_habil(d, a)]
for tk in sorted(a.get("cache/indice") or {}):
    velas = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    hay = {v["fecha"] for v in velas}
    vivo = next((v["fecha"] for v in velas if v.get("volumen") and v["fecha"] >= "2026-10-20"), None)
    faltan = [f for f in H if vivo and f > vivo and f not in hay]
    if not faltan:
        continue
    for _ in range(3):
        crudas = byma.historial(tk, date(2026, 11, 5), date(2026, 12, 28))
        if crudas:
            break
        time.sleep(3)
    else:
        print("SINBYMA", tk, faltan)
        continue
    time.sleep(0.15)
    ok, cr = byma.en_escala(crudas, velas), {r["fecha"]: r for r in crudas}
    for f in faltan:
        x = cr.get(f)
        if not x or not x.get("volumen"):
            print("NOOP", tk, f)
        elif f in ok:
            print("FIX|" + json.dumps({"t": tk, "f": f, "de": None, "a": [ok[f][c] for c in C]}))
        else:
            print("DUDA|" + json.dumps({"t": tk, "f": f, "b": [x[c] for c in C]}))
