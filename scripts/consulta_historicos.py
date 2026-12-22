"""Consulta de solo lectura de los historicos guardados de la mesa (cualquier papel, sin IOL).

CONSULTA="CGPA2,GGAL:60" -> ultimas 60 ruedas de cada uno (por defecto 60, maximo 8 papeles).
Los logs son publicos: solo imprime precios y volumenes, nunca cartera, avisos ni capital."""
import os
import re
from collections import Counter

from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
q, _, r = os.environ["CONSULTA"].upper().partition(":")
ruedas = max(1, min(int(r) if r.strip().isdigit() else 60, 400))
tks = [t for t in (x.strip() for x in q.split(",")) if re.fullmatch(r"[A-Z0-9.]{1,12}", t)][:8]

ind = a.get("cache/indice") or {}
c = Counter(str(v.get("hasta")) for v in ind.values() if isinstance(v, dict))
print(f"::notice::BASE: {len(ind)} papeles guardados. Ultima rueda guardada (fecha: papeles): "
      + ", ".join(f"{f}: {n}" for f, n in sorted(c.items(), reverse=True)[:6]))
for t in tks:
    v = (a.get(f"cache/lote/{t[0]}") or {}).get(t) or a.get(f"cache/diario/{t}") or []
    if not v:
        print(f"::notice::{t}: no esta en la base")
        continue
    print(f"::notice::{t}: {len(v)} ruedas, {v[0]['fecha']} a {v[-1]['fecha']}. fecha/ap/max/min/cierre/vol: " + "; ".join(
        f"{x['fecha'][2:]} {x.get('apertura')} {x.get('maximo')} {x.get('minimo')} {x.get('cierre')} {x.get('volumen')}" for x in v[-min(ruedas, 60):]))
    for x in v[-ruedas:]:  # todo el detalle queda en el log
        print(t, x["fecha"], x.get("apertura"), x.get("maximo"), x.get("minimo"), x.get("cierre"), x.get("volumen"))
