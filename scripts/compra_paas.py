"""Compra real: 2 CEDEAR PAAS (Pan American Silver) a $20.870 promedio el 04/12 11:24, en dos órdenes límite: 1 a $20.890 (24hs, liquida 09/12, gastos $126,38) y 1 a $20.850 (contado inmediato, gastos $126,14), en otra ALyC.
Posición a meses: solo se vende por alarma, objetivo, fin de plazo o hecho relevante (las noticias de Pan American Silver siempre cuentan).
La alarma, el objetivo y el plazo salen del plan de la propuesta de la mesa si la hay; si no, alarma a -8% y plazo de 3 meses.
Solo imprime PAAS (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT, PRECIO, FECHA, GASTOS = "PAAS", 2, 20870.0, "2026-12-04", 252.52
VENCE_SIN_PLAN = "2027-03-04"  # 3 meses
a = almacen_por_defecto()
props = [p for p in (a.get("registro/propuestas") or []) if str(p.get("ticker", "")).upper() == TK and "2026-11-20" <= p.get("fecha", "") <= FECHA]
prop = max(props, key=lambda p: (p.get("fecha"), p.get("hora") or "")) if props else {}
pl = prop.get("plan") or {}
stop, obj, vence = pl.get("stop"), pl.get("objetivo"), pl.get("vence")
print(f"::notice::propuesta: {prop.get('fecha') or 'no'} · línea {prop.get('linea', 'corto')} · hora {prop.get('hora')} · "
      f"entrada {pl.get('entrada')} · stop {stop} · objetivo {obj} · vence {vence} · meses {prop.get('meses')}")
if not stop:  # sin plan guardado: alarma a -8%
    stop = round(PRECIO * 0.92)
origen = (f"recomendada por la mesa ({prop['fecha'][8:]}/{prop['fecha'][5:7]} {prop.get('hora') or ''}); " if prop.get("fecha") else "")
pos = {"ticker": TK, "cantidad": CANT, "precio": PRECIO, "fecha": FECHA, "gastos_compra": GASTOS,
       "plazo_motivo": origen + "posición a meses, comprada con límite el 04/12 11:24 (dos órdenes de 1): se vende por alarma, objetivo, fin de plazo o hecho relevante",
       "alertas": [{"id": f"stop-{TK}-0412", "tipo": "baja", "nivel": float(stop), "moneda": "ARS", "creada": FECHA,
                    "nota": f"Alarma de venta ({(float(stop) / PRECIO - 1) * 100:+.1f}% de tu compra): la idea no se dio."}]}
if not vence:  # sin plazo del plan: lo cargamos nosotros para que la mesa la trate como posición a meses
    pos["vence"] = VENCE_SIN_PLAN
if obj:
    pos["objetivo_idea"] = float(obj)
if prop.get("id"):
    pos["propuesta_id"] = prop["id"]
cart = a.get("usuario/cartera") or []
if not any(str(x.get("ticker", "")).upper() == TK for x in cart):
    cart.append(pos)
    a.put("usuario/cartera", cart)
    print("::notice::PAAS cargada en la cartera")
else:
    print("::notice::PAAS ya estaba en la cartera (no se tocó)")
print("::notice::posición: " + json.dumps(next(x for x in cart if str(x.get("ticker", "")).upper() == TK), ensure_ascii=False))
