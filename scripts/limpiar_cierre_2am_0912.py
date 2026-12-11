"""09/12 (Clau): el respaldo de GitHub del cierre llegó a las 2 AM del 09/12 y corrió el "diario" con fecha de hoy:
dejó arriba de todo el aviso "17:15 Revisión del día" (CEPU cerró en...) y velas del 09/12 con los precios de la última
rueda. Se borra el aviso y esas velas (si quedaran, el cierre de esta tarde no pondría las de verdad: no duplica fechas)."""
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto

F = "2026-12-09"
a = almacen_por_defecto()
al = a.get("ui/alertas") or []
nuevo = [x for x in al if not (x.get("tipo") == "revision" and x.get("fecha") == F)]
a.put("ui/alertas", nuevo)
c = CacheHistorico(a, None)
n = 0
for tk in list(c.indice):
    v = c.velas(tk)
    w = [x for x in v if x.get("fecha") != F]
    if len(w) != len(v):
        n += len(v) - len(w)
        c._mem[tk.upper()] = w
        c._sucio.add(tk.upper())
c.guardar()
print(f"::notice::avisos borrados {len(al) - len(nuevo)}, velas del {F} borradas {n}")
