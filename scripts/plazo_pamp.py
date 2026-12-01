"""01/12: Clau no quiere salir de PAMP si hay proyección de suba; acepta tenerla unos meses.
El plazo corto del plan (vencía el 02/12) pasa a posición de 3 meses (hasta el 01/03/2027), como EDN/BYMA/METR.
Objetivo: el del plan (5.387,5). Alarma de venta: 4.090, apenas debajo del soporte de 4.102,5 (si lo pierde, la idea se rompió).
Solo toca e imprime PAMP (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK = "PAMP"
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next((c for c in cart if str(c.get("ticker", "")).upper() == TK), None)
if not pos:
    print("::notice::PAMP no está en la cartera (no se tocó nada)")
    raise SystemExit(0)
pos["vence"] = "2027-03-01"
pos["plazo_motivo"] = "posición a 3 meses (decisión de Clau del 01/12: mantener mientras haya proyección de suba)"
pos["objetivo_idea"] = float(pos.get("objetivo_idea") or 5387.5)
pos["alertas"] = [x for x in (pos.get("alertas") or []) if x.get("tipo") != "baja"] + [
    {"id": "stop-PAMP-0112", "tipo": "baja", "nivel": 4090.0, "moneda": "ARS", "creada": "2026-12-01",
     "nota": "Alarma de venta: perdió el soporte de 4.102,5 (la idea de suba se rompió)."}]
a.put("usuario/cartera", cart)
dec = a.get("usuario/decisiones_cartera") or {}
dec = dec if isinstance(dec, dict) else {}
dec[TK] = {"fecha": "2026-12-01", "accion": "mantener", "sugerida": None, "detalle": "Clau decide mantener a 3 meses"}
a.put("usuario/decisiones_cartera", dec)
av = a.get("cartera/avisados") or {}
av.pop(TK, None)
a.put("cartera/avisados", av)
print("::notice::" + json.dumps(pos, ensure_ascii=False)[:900])
