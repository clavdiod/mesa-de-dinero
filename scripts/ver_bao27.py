"""Solo lectura: muestra la posición BAO27 de la cartera (todas las líneas). Solo BAO27."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
for c in a.get("usuario/cartera") or []:
    if str(c.get("ticker", "")).upper() == "BAO27":
        print("::notice::" + json.dumps(c, ensure_ascii=False)[:2500])
pan = (a.get("ui/panel") or {}).get("titulos") or {}
print("::notice::precio BAO27 panel: " + str(pan.get("BAO27")))
