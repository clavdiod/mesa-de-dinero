"""14/12 (Clau, SPCE: "avisame, decime VENDER"): decidió salir de SPCE en un rebote. Marca `vender_en` en su posición:
VENDER directo si llega a 4.100 (recupera casi todo: -2% contra la compra; zona de los cierres del 9 al 11/12) o si cae a
3.163,12 (la alarma del plan, -25%). Solo toca SPCE y solo imprime SPCE (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
x = next((c for c in cart if str(c.get("ticker", "")).upper() == "SPCE"), None)
if not x:
    print("::notice::SPCE no está en la cartera: no se tocó nada")
else:
    x["vender_en"] = {"sube": 4100.0, "baja": 3163.12, "desde": "2026-12-14",
                      "motivo": "La compra fue un pánico en una empresa que pierde plata y emite acciones (sin ventaja en 10 años de historia)."}
    x["plazo_motivo"] = (x.get("plazo_motivo") or "") + "; 14/12: Clau decide salir en un rebote (VENDER a 4.100 o si cae a 3.163,12)"
    a.put("usuario/cartera", cart)
    y = next(c for c in (a.get("usuario/cartera") or []) if str(c.get("ticker", "")).upper() == "SPCE")
    print(f"::notice::SPCE marcada: vender_en={y.get('vender_en')}")
