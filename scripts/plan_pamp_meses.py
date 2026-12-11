"""01/12: PAMP pasa de idea corta (vencía el 02/12) a posición de meses, por pedido de Clau ("si la tengo que mantener unos
meses está bien") y el análisis de hoy: balance 3T muy bueno (ganancia x6, EBITDA +23%), recupera desde el piso de noviembre.
Plazo 26/02/2027, alarma de venta 4.050 (debajo del piso de noviembre, 4.070), objetivo 5.300 (vuelta al rango de octubre).
Solo imprime PAMP (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, VENCE, ALARMA, OBJ = "PAMP", "2027-02-26", 4050.0, 5300.0
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next((x for x in cart if str(x.get("ticker", "")).upper() == TK), None)
if not pos:
    print("::notice::PAMP no está en la cartera: no se tocó nada")
    raise SystemExit
print("::notice::antes: " + json.dumps({k: pos.get(k) for k in ("vence", "objetivo_idea", "alertas", "plazo_motivo")}, ensure_ascii=False))
pos["vence"] = VENCE
pos["plazo_motivo"] = "posición de meses (01/12): balance 3T fuerte y recupera; se revisa cada día con la alarma y el objetivo"
pos["objetivo_idea"] = OBJ
al = [x for x in pos.get("alertas") or [] if x.get("tipo") != "baja"]
al.append({"id": f"stop-{TK}-0112", "tipo": "baja", "nivel": ALARMA, "moneda": "ARS", "creada": "2026-12-01",
           "nota": f"Alarma de venta ({(ALARMA / float(pos.get('precio') or 4290) - 1) * 100:+.1f}% de tu compra): perdió el piso de noviembre, la idea no se dio."})
pos["alertas"] = al
a.put("usuario/cartera", cart)
print("::notice::después: " + json.dumps({k: pos.get(k) for k in ("vence", "objetivo_idea", "alertas", "plazo_motivo")}, ensure_ascii=False))
