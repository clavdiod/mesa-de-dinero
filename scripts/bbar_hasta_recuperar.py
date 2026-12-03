"""03/12 (Clau): BBAR se mantiene hasta recuperar la compra (precio + gastos); ese día la mesa la analiza y avisa, y desde
ahí sigue como el resto de la cartera. Solo toca BBAR y solo imprime BBAR (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.agentes.veredicto_alarma import precio_recupero
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
x = next((c for c in cart if str(c.get("ticker", "")).upper() == "BBAR"), None)
if not x:
    print("::notice::BBAR no está en la cartera: no se tocó nada")
else:
    x["hasta_recuperar"] = True
    x["plazo_motivo"] = (x.get("plazo_motivo") or "") + "; 03/12: Clau la mantiene hasta recuperar la compra y después decide el análisis diario"
    a.put("usuario/cartera", cart)
    print(f"::notice::BBAR marcada: se mantiene hasta {precio_recupero(x)} (compra {x.get('precio')} + gastos)")
