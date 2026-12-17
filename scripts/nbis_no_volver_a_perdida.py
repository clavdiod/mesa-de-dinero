"""17/12 (Clau: "dale"): NBIS ya recuperó (+3,4%); se mantiene, pero si vuelve al precio de compra (6.465) la app dice VENDER
una vez (marca `vender_en` solo con piso). Solo imprime NBIS (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
x = next((c for c in cart if str(c.get("ticker", "")).upper() == "NBIS"), None)
if not x:
    print("::notice::NBIS no está en la cartera: no se tocó nada")
else:
    x["vender_en"] = {"baja": 6465.0, "desde": "2026-12-17",
                      "motivo": "Ya recuperó la compra: se mantiene, pero no se deja volver a pérdida (Baird bajó a neutral por riesgo de financiación)."}
    x["plazo_motivo"] = (x.get("plazo_motivo") or "") + "; 17/12: Clau mantiene NBIS, VENDER si vuelve a 6.465 (la compra)"
    a.put("usuario/cartera", cart)
    y = next(c for c in (a.get("usuario/cartera") or []) if str(c.get("ticker", "")).upper() == "NBIS")
    print(f"::notice::NBIS marcada: {'sí' if y.get('vender_en') else 'NO'}")
