"""26/12: agrega la rueda del 7/12 (con respaldo) y saca ese día de los feriados guardados. ESCRIBE. Correr con la mesa cerrada."""
import json
from mesa.datos import reparar
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.config import RAIZ
N = "2026-12-07"
a = almacen_por_defecto()
print("::notice::", reparar.aplicar(CacheHistorico(a), json.loads((RAIZ / "config" / f"reparacion_ruedas_{N}.json").read_text(encoding="utf-8")), N))
f = a.get("ref/feriados_2026") or []
if N in f:
    a.put("ref/feriados_2026", [d for d in f if d != N])
print("::notice:: 7/12 en feriados:", N in (a.get("ref/feriados_2026") or []))
