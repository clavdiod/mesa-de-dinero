"""Compra real: 1.616.000 VN BAO27 a $95,68 cada 100 VN el 11/12 11:04 (a mercado, liquida 24hs el 14/12, gastos $8.606,92), en otra ALyC.
Se suma a la posición que ya estaba: 1.084.872 VN a $1.004,98 (cargada en otra escala: pasa a $100,498 cada 100 VN, la de BYMA).
Total: 2.700.872 VN a $97,62 promedio cada 100 VN. Solo toca BAO27 y solo imprime BAO27 (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT_NUEVA, PRECIO_NUEVO, GASTOS = "BAO27", 1616000, 95.68, 8606.92
CANT_VIEJA, PRECIO_VIEJO_100 = 1084872, 100.498
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = [x for x in cart if str(x.get("ticker", "")).upper() == TK]
print("::notice::antes: " + json.dumps(pos, ensure_ascii=False))
if len(pos) != 1:
    raise SystemExit(f"esperaba 1 línea de {TK}, hay {len(pos)}: no se toca nada")
p = pos[0]
if int(p.get("cantidad") or 0) != CANT_VIEJA:
    raise SystemExit(f"{TK} ya no tiene {CANT_VIEJA} VN (¿ya se sumó?): no se toca nada")
total = CANT_VIEJA + CANT_NUEVA
p["cantidad"] = total
p["precio"] = round((CANT_VIEJA * PRECIO_VIEJO_100 + CANT_NUEVA * PRECIO_NUEVO) / total, 3)
p["gastos_compra"] = round(float(p.get("gastos_compra") or 0) + GASTOS, 2)
p["nota"] = (f"Precio cada 100 VN. 1.084.872 VN a $100,498 + 1.616.000 VN a $95,68 comprados el 11/12/2026 11:04 "
             f"(liquida 14/12, gastos $8.606,92).")
a.put("usuario/cartera", cart)
print("::notice::después: " + json.dumps(p, ensure_ascii=False))
