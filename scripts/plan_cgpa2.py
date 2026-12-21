"""21/12: CGPA2 se compró sin propuesta de la mesa. Los analistas arman el plan con la misma regla de las posiciones a 3 meses
(alarma debajo del mínimo del año si queda entre -12% y -25%; si no, -25%; objetivo +20%), ficha en frío y gráfico,
y se actualiza la posición. Solo toca CGPA2 y solo imprime CGPA2."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos.cache import CacheHistorico
from mesa.agentes import ficha_frio, estructura
TK, PRECIO = "CGPA2", 1470.0
a = almacen_por_defecto()
vel = CacheHistorico(a).velas(TK) or []
print(f"::notice::velas {len(vel)} · último cierre {vel[-1]['cierre'] if vel else None}")
min_1a = min((v["minimo"] or v["cierre"]) for v in vel[-250:]) if vel else None
m_ = min_1a * 0.98 if min_1a else None
stop = round(m_ if m_ and PRECIO * 0.75 <= m_ <= PRECIO * 0.88 else PRECIO * 0.75, 2)
obj = round(PRECIO * 1.20, 2)
plan = {"ticker": TK, "entrada": PRECIO, "stop": stop, "objetivo": obj}
if vel:
    est = estructura.leer(vel[-300:], PRECIO, "acciones") or {}
    f = ficha_frio.ficha(vel[-400:], PRECIO, plan, est, [], "acciones")
    print("::notice::GRAFICO " + estructura.frase(est))
    print("::notice::FICHA " + ficha_frio.texto(f).replace("\n", " ")[:3000])
seg = ((a.get("ui/estado") or {}).get("seguimiento_cartera") or {}).get(TK) or {}
print(f"::notice::MESA hoy: {seg.get('titular')} · {str(seg.get('por_que') or '')[:400]}")
cart = a.get("usuario/cartera") or []
p = next((x for x in cart if str(x.get("ticker", "")).upper() == TK), None)
if not p:
    raise SystemExit("CGPA2 no está en la cartera")
p["alertas"] = [x for x in (p.get("alertas") or []) if x.get("tipo") != "baja"] + [
    {"id": "stop-CGPA2-2112", "tipo": "baja", "nivel": stop, "moneda": "ARS", "creada": "2026-12-21",
     "nota": f"Alarma de venta ({(stop / PRECIO - 1) * 100:+.1f}% de tu compra), plan de los analistas: la idea no se dio."}]
p["objetivo_idea"] = obj
p["plazo_motivo"] = "plan armado por los analistas (sin propuesta de la mesa): posición a 3 meses; se vende por alarma, objetivo, fin de plazo o hecho relevante"
a.put("usuario/cartera", cart)
print(f"::notice::min 1 año {min_1a} · plan: " + json.dumps(p, ensure_ascii=False))
