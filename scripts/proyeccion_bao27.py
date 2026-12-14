"""Solo lectura: pagos futuros de BAO27 cada 100 VN (cronograma corregido) y la tasa que usa BYMA."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import bymaeduca
a = almacen_por_defecto()
x = bymaeduca.flujos_guardados(a).get("BAO27") or {}
print("::notice::meta: " + json.dumps({k: v for k, v in x.items() if k != "flujos"}, ensure_ascii=False)[:1500])
print("::notice::flujos: " + json.dumps(x.get("flujos") or [], ensure_ascii=False)[:3000])
