"""17/12 (Clau: "eso de que la venta sale sola cuando llegue ahí, no: analizar si conviene mantener o no").
En una posición a meses, llegar al objetivo del plan no vende la mitad por regla: deciden los agentes."""
from datetime import date

from mesa.agentes import seguimiento_cartera as segc
from mesa.agentes.veredicto_alarma import _motivos

HOY = date(2026, 12, 17)
POS = {"ticker": "MRVL", "cantidad": 3, "precio": 19283.33, "fecha": "2026-12-03", "vence": "2027-03-03", "propuesta_id": "x1"}
PROY = {"MRVL": {"grupo": "cedears", "precio": 23200.0, "resultado_pct": 20.3, "consejo": "Tomar ganancia",
                 "motivo": "Llegó al objetivo del plan", "objetivo": 23112.0, "piso": 14445.0, "max_desde_compra": 23300.0,
                 "rango_1m": [19000.0, 27000.0]}}
PROPS = [{"id": "x1", "ticker": "MRVL", "linea": "posicion", "decision": "aprobada"}]


def _armar(an):
    seg, _ = segc.armar([POS], PROY, {}, PROPS, [], {}, {}, HOY, "13:30", analizar_salida=lambda *a: an)
    return seg["MRVL"]


def test_en_el_objetivo_con_agentes_a_favor_se_mantiene():
    s = _armar({"puntaje": 1, "a_favor": ["MACD positivo"], "en_contra": [], "accion": "vender_mitad", "texto": ""})
    assert s["sugerida"] == "mantener" and "Llegó al objetivo" in s["por_que"] and "VENDER" not in s["titular"]


def test_en_el_objetivo_con_agentes_divididos_no_vende_la_mitad():
    s = _armar({"puntaje": 0, "a_favor": ["MACD positivo"], "en_contra": ["el gráfico sigue cayendo"], "accion": "vender_mitad", "texto": ""})
    assert s["sugerida"] == "mantener"


def test_en_el_objetivo_con_agentes_en_contra_sugiere_vender():
    s = _armar({"puntaje": -2, "a_favor": [], "en_contra": ["MACD negativo", "el gráfico sigue cayendo"], "accion": "vender_todo", "texto": ""})
    assert s["sugerida"] == "vender_todo" and "ven más motivos para que baje" in s["por_que"]


def test_pasar_el_objetivo_no_es_motivo_de_salir_si_el_rango_ve_suba():
    est = {"proyeccion_cartera": {"MRVL": {"potencial_pct": -0.4, "objetivo": 23112.0, "rango_1m": [19000.0, 27000.0]}}}
    salir, _, _, _ = _motivos("MRVL", POS, 23200.0, est, {}, None)
    assert "no le ven más recorrido" not in salir
    est["proyeccion_cartera"]["MRVL"]["rango_1m"] = [19000.0, 23500.0]
    salir, _, _, _ = _motivos("MRVL", POS, 23200.0, est, {}, None)
    assert "no le ven más recorrido" in salir
