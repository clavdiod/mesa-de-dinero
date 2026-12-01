"""01/12: BYMA es una posición a 3 meses (stop del plan 147, objetivo 245, vence 24/02/27). El 01/12 10:58 se guardó desde
el cartel de la app la alarma 'subir a 202,88' (regla de asegurar la mitad de la ganancia, que no va en posiciones a meses)
y reemplazó al stop del plan. Vuelve el stop del plan y la decisión queda como 'mantener'. Solo toca BYMA."""
from mesa.nucleo.almacen import almacen_por_defecto
TK = "BYMA"
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
for c in cart:
    if str(c.get("ticker", "")).upper() == TK:
        quitadas = [x.get("id") for x in c.get("alertas") or [] if x.get("tipo") == "baja" and "lo subiste" in str(x.get("nota", ""))]
        c["alertas"] = [x for x in c.get("alertas") or [] if x.get("id") not in quitadas or not x.get("id")]
        c["alertas"] = [x for x in c["alertas"] if "lo subiste" not in str(x.get("nota", ""))]
        if not any(x.get("tipo") == "baja" for x in c["alertas"]):
            c["alertas"].append({"tipo": "baja", "nivel": 147.0, "moneda": "ARS", "nota": "Alarma de venta, stop del plan (posición 3 meses)"})
        a.put("usuario/cartera", cart)
        d = a.get("alertas/disparadas") or {}
        for i in quitadas:
            d.pop(i, None) if isinstance(d, dict) else None
        if isinstance(d, dict):
            a.put("alertas/disparadas", d)
        dec = a.get("usuario/decisiones_cartera") or {}
        dec[TK] = {"fecha": "2026-12-01", "accion": "mantener", "sugerida": "mantener", "detalle": "vuelve el stop del plan (posición a meses)"}
        a.put("usuario/decisiones_cartera", dec)
        print(f"::notice::BYMA: alarmas ahora {[x.get('nivel') for x in c['alertas']]}")
