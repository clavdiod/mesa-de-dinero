"""21/12: CGPA2 sí la propuso la mesa (16:15, compra grande revisada: ENTRAR). Ese aviso no queda en registro/propuestas
(va a papel/compras_grandes sin el plan), por eso compra_cgpa2 no lo encontró. Se pone el plan de ese aviso:
alarma 1.293,60 (-12%), objetivo 1.822,80 (+24%), plazo alrededor de un mes. Solo toca e imprime CGPA2."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, PRECIO, STOP, OBJ, VENCE = "CGPA2", 1470.0, 1293.60, 1822.80, "2027-01-21"
a = almacen_por_defecto()
caso = next((x for x in (a.get("papel/compras_grandes") or []) if x.get("id") == f"{TK}-2026-12-21"), None)
print("::notice::compra grande: " + json.dumps(caso, ensure_ascii=False)[:800])
cart = a.get("usuario/cartera") or []
p = next((x for x in cart if str(x.get("ticker", "")).upper() == TK), None)
if not p:
    raise SystemExit("CGPA2 no está en la cartera")
p["alertas"] = [x for x in (p.get("alertas") or []) if x.get("tipo") != "baja"] + [
    {"id": "stop-CGPA2-2112", "tipo": "baja", "nivel": STOP, "moneda": "ARS", "creada": "2026-12-21",
     "nota": "Alarma de venta del plan de la mesa (-12,0% de tu compra): la idea no se dio."}]
p["objetivo_idea"] = OBJ
p["vence"] = VENCE
p["plazo_motivo"] = "recomendada por la mesa (21/12 16:15, compra grande revisada: entrar); plazo alrededor de un mes"
p["propuesta_id"] = f"{TK}-2026-12-21"
a.put("usuario/cartera", cart)
print("::notice::posición: " + json.dumps(p, ensure_ascii=False))
