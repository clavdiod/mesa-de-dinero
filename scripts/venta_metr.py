"""Venta real parcial: 31 METR a $2.410,09 promedio el 23/12 11:56 (a mercado, gastos estimados $452,01). Quedan 13,
con alarma de venta en $2.312 (mínimo del 16/12) si no había una más alta. Solo toca e imprime METR (logs públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT, PRECIO, FECHA, GASTOS, STOP, ANTES = "METR", 31, 2410.09, "2026-12-23", 452.01, 2312.0, 44
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next(x for x in cart if str(x.get("ticker", "")).upper() == TK)
ops = a.get("usuario/operaciones") or []
ops = ops if isinstance(ops, list) else []
print(f"::notice::METR antes: {json.dumps(pos, ensure_ascii=False)}")
ya = any(isinstance(o, dict) and o.get("ticker") == TK and o.get("fecha") == FECHA for o in ops)
hay = int(float(pos["cantidad"]))
if ya or hay != ANTES:
    raise SystemExit(f"::error::no se tocó nada: venta ya anotada={ya}, cantidad cargada={hay} (se esperaban {ANTES})")
compra = float(pos["precio"])
bruta = round((PRECIO - compra) * CANT)
op = {"fecha": FECHA, "ticker": TK, "cantidad": CANT, "precio": PRECIO, "compra": compra, "fecha_compra": pos.get("fecha"),
      "resultado_pct": round((PRECIO / compra - 1) * 100, 2), "ganancia": bruta, "gastos_venta": GASTOS,
      "ganancia_neta_venta": round(bruta - GASTOS)}
ops.insert(0, op)
resto = hay - CANT
pos["cantidad"] = resto
if pos.get("gastos_compra"):  # los gastos de compra se reparten: queda la parte de las que siguen
    pos["gastos_compra"] = round(float(pos["gastos_compra"]) * resto / hay, 2)
al = pos.get("alertas") or []
if not any(x.get("tipo") == "baja" and float(x.get("nivel") or 0) >= STOP for x in al):
    al = [x for x in al if x.get("tipo") != "baja"]
    al.append({"id": "stop-METR-2312", "tipo": "baja", "nivel": STOP, "moneda": "ARS", "creada": FECHA, "dejar_correr": True,
               "nota": "Alarma de venta de las 13 que quedan (mínimo del 16/12); la inversión ya está recuperada."})
pos["alertas"] = al
a.put("usuario/cartera", cart)
a.put("usuario/operaciones", ops)
dec = a.get("usuario/decisiones_cartera") or {}
dec = dec if isinstance(dec, dict) else {}
dec[TK] = {"fecha": FECHA, "accion": "vender_mitad", "sugerida": "vender_mitad",
           "detalle": "vendiste 31 a 2.410,09 y recuperaste la inversión; quedan 13 con alarma en 2.312"}
a.put("usuario/decisiones_cartera", dec)
q = next(x for x in (a.get("usuario/cartera") or []) if str(x.get("ticker", "")).upper() == TK)
v = next((o for o in (a.get("usuario/operaciones") or []) if o.get("ticker") == TK and o.get("fecha") == FECHA), None)
print(f"::notice::METR ahora: {json.dumps(q, ensure_ascii=False)}")
print(f"::notice::venta anotada: {json.dumps(v, ensure_ascii=False)}")
