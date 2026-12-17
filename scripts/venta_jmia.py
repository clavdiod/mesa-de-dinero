"""Venta real: 22 JMIA a $7.250 el 17/12 13:49 (orden límite, gastos estimados $964,97, liquida 18/12). La mesa la sugería
(en contra, de las más débiles, empresa que pierde plata). Los logs son públicos: solo imprime si quedó cargada."""
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT, PRECIO, FECHA, HORA, GASTOS = "JMIA", 22, 7250.0, "2026-12-17", "13:49", 964.97
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next((x for x in cart if str(x.get("ticker", "")).upper() == TK), None)
ops = a.get("usuario/operaciones") or []
ops = ops if isinstance(ops, list) else []
if pos is None:
    print(f"::notice::{TK} no está en la cartera: no se tocó nada")
else:
    COMPRA = float(pos["precio"]); cant = min(CANT, int(float(pos["cantidad"])))
    if not any(isinstance(o, dict) and o.get("ticker") == TK and o.get("fecha") == FECHA for o in ops):
        bruta = round((PRECIO - COMPRA) * cant)
        ops.insert(0, {"fecha": FECHA, "hora": HORA, "ticker": TK, "cantidad": cant, "precio": PRECIO, "compra": COMPRA,
                       "fecha_compra": pos.get("fecha"), "resultado_pct": round((PRECIO / COMPRA - 1) * 100, 2), "ganancia": bruta,
                       "gastos_venta": GASTOS, "ganancia_neta_venta": round(bruta - GASTOS), "liquida": "2026-12-18",
                       "motivo": "17/12: la mesa sugería vender (en contra, de las más débiles, empresa que pierde plata) y ya había recuperado la compra."})
        a.put("usuario/operaciones", ops)
    resto = int(float(pos["cantidad"])) - cant
    if resto > 0:
        pos["cantidad"] = resto
        a.put("usuario/cartera", cart)
    else:
        a.put("usuario/cartera", [x for x in cart if str(x.get("ticker", "")).upper() != TK])
        for k in ("usuario/decisiones_cartera", "cartera/avisados"):
            d = a.get(k) or {}
            if isinstance(d, dict) and TK in d:
                d.pop(TK, None); a.put(k, d)
    quedo = any(str(x.get("ticker", "")).upper() == TK for x in (a.get("usuario/cartera") or []))
    print(f"::notice::{TK} venta anotada: {'sí' if any(isinstance(o, dict) and o.get('ticker') == TK and o.get('fecha') == FECHA for o in (a.get('usuario/operaciones') or [])) else 'NO'}"
          f" · sigue en cartera: {'sí' if quedo else 'no'}")
