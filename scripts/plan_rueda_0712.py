"""26/12: PLAN para agregar la rueda del 7/12/2026 (hubo mercado, pero estaba cargada como día sin rueda). NO escribe nada, sin IOL."""
import json
import time
from datetime import date
from mesa.datos import byma
from mesa.nucleo.almacen import almacen_por_defecto
F = "2026-12-07"
a = almacen_por_defecto()
print("FERIADO_GUARDADO", F in (a.get("ref/feriados_2026") or []))
for tk in sorted(a.get("cache/indice") or {}):
    velas = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    vivo = next((v["fecha"] for v in velas if v.get("volumen") and v["fecha"] >= "2026-10-20"), None)
    v = next((v for v in velas if v["fecha"] == F), None)
    if not vivo or vivo > F or v:
        print("NO", tk, "ya la tiene" if v else "sin historia viva")
        continue
    crudas = byma.historial(tk, date(2026, 11, 10), date(2026, 12, 24))
    time.sleep(0.15)
    x = byma.en_escala(crudas, velas).get(F)
    op = any(r["fecha"] == F and r.get("volumen") for r in crudas)
    ant = next((r["cierre"] for r in reversed(velas) if r["fecha"] < F), None)
    if x and x.get("volumen"):
        print("FIX|" + json.dumps({"t": tk, "f": F, "de": None, "a": [x[c] for c in ("apertura", "maximo", "minimo", "cierre", "volumen")], "ant": ant}))
    else:
        print("NO", tk, "operó, escala dudosa" if op else "no operó")
