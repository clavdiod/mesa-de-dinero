"""Compra real: 108 CGPA2 (Camuzzi Gas Pampeana) a $1.470 promedio el 21/12 16:18 (límite, liquida 24hs el 22/12, gastos $960,49), en otra ALyC.
Posición a meses: solo se vende por alarma, objetivo, fin de plazo o hecho relevante (las noticias de Camuzzi siempre cuentan).
La alarma, el objetivo y el plazo salen del plan de la propuesta de la mesa si la hay; si no, alarma a -8% y plazo de 3 meses.
Solo imprime CGPA2 (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, CANT, PRECIO, FECHA, GASTOS = "CGPA2", 108, 1470.0, "2026-12-21", 960.49
VENCE_SIN_PLAN = "2027-03-22"  # 3 meses
a = almacen_por_defecto()
props = [p for p in (a.get("registro/propuestas") or []) if str(p.get("ticker", "")).upper() == TK and "2026-12-14" <= p.get("fecha", "") <= FECHA]
prop = max(props, key=lambda p: (p.get("fecha"), p.get("hora") or "")) if props else {}
pl = prop.get("plan") or {}
stop, obj, vence = pl.get("stop"), pl.get("objetivo"), pl.get("vence")
print(f"::notice::propuesta: {prop.get('fecha') or 'no'} · línea {prop.get('linea', 'corto')} · hora {prop.get('hora')} · "
      f"entrada {pl.get('entrada')} · stop {stop} · objetivo {obj} · vence {vence} · meses {prop.get('meses')}")
if not stop:  # sin plan guardado: alarma a -8%
    stop = round(PRECIO * 0.92)
origen = (f"recomendada por la mesa ({prop['fecha'][8:]}/{prop['fecha'][5:7]} {prop.get('hora') or ''}); " if prop.get("fecha") else "")
pos = {"ticker": TK, "cantidad": CANT, "precio": PRECIO, "fecha": FECHA, "gastos_compra": GASTOS,
       "plazo_motivo": origen + "posición a meses, comprada con límite el 21/12 16:18: se vende por alarma, objetivo, fin de plazo o hecho relevante",
       "alertas": [{"id": f"stop-{TK}-2112", "tipo": "baja", "nivel": float(stop), "moneda": "ARS", "creada": FECHA,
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
    print("::notice::CGPA2 cargada en la cartera")
else:
    print("::notice::CGPA2 ya estaba en la cartera (no se tocó)")
print("::notice::posición: " + json.dumps(next(x for x in cart if str(x.get("ticker", "")).upper() == TK), ensure_ascii=False))
