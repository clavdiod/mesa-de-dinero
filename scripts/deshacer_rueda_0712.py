"""26/12: saca la rueda del 7/12 y vuelve a marcar el día como feriado. ESCRIBE."""
from mesa.datos import reparar
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto
N = "2026-12-07"
a = almacen_por_defecto()
print("::notice::", reparar.deshacer(CacheHistorico(a), N))
a.put("ref/feriados_2026", sorted(set(a.get("ref/feriados_2026") or []) | {N}))
