"""Venta real parcial: 45 EDN a $1.343 promedio el 23/12 12:05 (a mercado, gastos estimados $365,63). Quedan 10.
Las alarmas no se tocan. Solo toca e imprime EDN (logs públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT, PRECIO, FECHA, GASTOS, ANTES = "EDN", 45, 1343.0, "2026-12-23", 365.63, 55
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next(x for x in cart if str(x.get("ticker", "")).upper() == TK)
ops = a.get("usuario/operaciones") or []
ops = ops if isinstance(ops, list) else []
ya = any(isinstance(o, dict) and o.get("ticker") == TK and o.get("fecha") == FECHA for o in ops)
hay = int(float(pos["cantidad"]))
if ya or hay != ANTES:
    raise SystemExit(f"::error::no se tocó nada: venta ya anotada={ya}, cantidad cargada={hay} (se esperaban {ANTES})")
compra = float(pos["precio"])
bruta = round((PRECIO - compra) * CANT)
ops.insert(0, {"fecha": FECHA, "ticker": TK, "cantidad": CANT, "precio": PRECIO, "compra": compra, "fecha_compra": pos.get("fecha"),
               "resultado_pct": round((PRECIO / compra - 1) * 100, 2), "ganancia": bruta, "gastos_venta": GASTOS,
               "ganancia_neta_venta": round(bruta - GASTOS)})
resto = hay - CANT
pos["cantidad"] = resto
if pos.get("gastos_compra"):  # queda la parte de los gastos de las que siguen
    pos["gastos_compra"] = round(float(pos["gastos_compra"]) * resto / hay, 2)
a.put("usuario/cartera", cart)
a.put("usuario/operaciones", ops)
dec = a.get("usuario/decisiones_cartera") or {}
dec = dec if isinstance(dec, dict) else {}
dec[TK] = {"fecha": FECHA, "accion": "vender_mitad", "sugerida": "vender_mitad", "detalle": "vendiste 45 a 1.343; quedan 10"}
a.put("usuario/decisiones_cartera", dec)
q = next(x for x in (a.get("usuario/cartera") or []) if str(x.get("ticker", "")).upper() == TK)
v = next((o for o in (a.get("usuario/operaciones") or []) if o.get("ticker") == TK and o.get("fecha") == FECHA), None)
print(f"::notice::EDN ahora: {json.dumps(q, ensure_ascii=False)}")
print(f"::notice::venta anotada: {json.dumps(v, ensure_ascii=False)}")
