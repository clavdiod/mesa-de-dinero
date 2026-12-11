"""04/12 (Clau): lunes 7 y martes 8 de diciembre de 2026 no hay rueda en Argentina. Los suma a ref/feriados_2026 (lo lee
el reloj del Worker para no disparar rondas, revisión de la mañana ni tareas) y muestra qué días quedan con mercado."""
from datetime import date
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import es_dia_habil
a = almacen_por_defecto()
f = set(a.get("ref/feriados_2026") or []) | {"2026-12-07", "2026-12-08"}
a.put("ref/feriados_2026", sorted(f))
dias = [date(2026, 12, d) for d in range(4, 12)]
print("::notice::" + " · ".join(f"{d.strftime('%a %d')}: {'hay mercado' if es_dia_habil(d, a) else 'sin mercado'}" for d in dias) + f" · {len(f)} feriados en 2026")
