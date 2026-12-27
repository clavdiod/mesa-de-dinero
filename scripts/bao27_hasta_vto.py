"""11/12: Clau mantiene BAO27 hasta el vencimiento (01/10/2027): largo_plazo=true, vence=2027-10-01 y sin alarmas de salida.
Solo toca BAO27 y solo imprime BAO27."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = [x for x in cart if str(x.get("ticker", "")).upper() == "BAO27"]
if len(pos) != 1:
    raise SystemExit(f"esperaba 1 línea de BAO27, hay {len(pos)}")
p = pos[0]
p["largo_plazo"] = True
p["vence"] = "2027-10-01"
p["plazo_motivo"] = "la tenés hasta el vencimiento (01/10/2027): no se vende"
p["alertas"] = [x for x in (p.get("alertas") or []) if x.get("tipo") != "baja"]
a.put("usuario/cartera", cart)
print("::notice::BAO27: " + json.dumps(p, ensure_ascii=False))
