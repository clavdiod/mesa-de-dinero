"""27/12/2026 (Clau): total si saltan todas las alarmas y si todo llega al objetivo. Solo informa."""
import json

from mesa.agentes import riesgo_abierto as R

PRE = {"AAA": {"ultimo": 100.0, "grupo": "acciones"}, "BBB": {"ultimo": 200.0, "grupo": "cedears"}, "AL30": {"ultimo": 900.0, "grupo": "soberanos"}}


def _p(tk, q, compra, alarma=None):
    return {"ticker": tk, "cantidad": q, "precio": compra, "alertas": [{"tipo": "baja", "nivel": alarma, "moneda": "ARS"}] if alarma else []}


def test_suma_a_mano():
    # comisión de venta 0,6%. AAA: 10 x (90 x 0,994 - 100) = -105,4. BBB: 5 x (180 x 0,994 - 200) = -105,4
    # objetivos: 10 x (120 x 0,994 - 100) = 192,8 y 5 x (250 x 0,994 - 200) = 242,5 -> 435,3
    r = R.calcular([_p("AAA", 10, 80, 90), _p("BBB", 5, 210, 180)], PRE, {"AAA": {"objetivo": 120}, "BBB": {"objetivo": 250}})
    assert abs(r["a_alarmas"] + 210.8) < 1e-6 and r["valor"] == 2000 and r["n_alarma"] == 2
    assert abs(r["a_objetivos"] - (10 * (120 * .994 - 100) + 5 * (250 * .994 - 200))) < 1e-6
    assert abs(r["contra_compra"] - (10 * (90 * .994 - 80 * 1.006) + 5 * (180 * .994 - 210 * 1.006))) < 1e-6
    a, b = R.lineas(r)
    assert "-$211 desde hoy (-10,5%" in a and "+$435 desde hoy (+21,8%" in b


def test_lo_que_falta_se_nombra():
    c = [_p("AAA", 10, 80), _p("BBB", 5, 150), _p("NADA", 1, 1, 1), _p("BBBD", 1, 1, 1), _p("AL30", 100, 800), _p("AAA", None, 80, 90)]
    r = R.calcular(c, PRE, {"BBB": {"piso": 180, "objetivo": 190}})
    assert r["sin_alarma"] == ["AAA"] and r["piso_mesa"] == ["BBB"] and r["pasados"] == ["BBB"] and r["faltan"] == ["NADA", "BBBD", "AAA"] and r["bonos"] == 1
    assert "su pérdida no está contada: AAA" in R.lineas(r)[-1]


def test_alarma_ya_tocada_va_al_precio_de_hoy():
    r = R.calcular([_p("AAA", 10, 120, 110)], PRE)
    assert r["tocadas"] == ["AAA"] and abs(r["a_alarmas"] + 10 * 100 * .006) < 1e-6


def test_no_toca_nada_y_no_imprime(monkeypatch, capsys):
    inf = {"texto": "t", "lineas": ["l"], "corto": "c", "urgente": False, "papeles": []}
    e = {"precios": PRE, "proyeccion_cartera": {}}
    x = R.agregar(inf, [_p("AAA", 10, 80, 90)], e)
    assert {k: x[k] for k in inf} == inf and x["riesgo_abierto"]["lineas"]
    json.dumps(x)
    assert R.agregar(inf, [], e) == inf and R.agregar(inf, [{"ticker": 5, "alertas": 3, "cantidad": 1}], {"precios": {"5": PRE["AAA"]}}) == inf
    assert "AAA" not in capsys.readouterr().out
    monkeypatch.setattr(R, "config", lambda: {})
    assert R.agregar(inf, [_p("AAA", 10, 80, 90)], e) is inf


def test_aclara_que_puede_abrir_mas_abajo():
    """28/12: la cuenta supone vender justo en la alarma; se aclara solo para lo que tiene y sin cambiar ningún número."""
    ced = R.lineas(R.calcular([_p("BBB", 5, 210, 180)], PRE))[0]
    assert "supone vender justo en la alarma" in ced and "en CEDEARs, 22 de cada 100" in ced and "argentinas" not in ced
    arg = R.lineas(R.calcular([_p("AAA", 10, 80, 90)], PRE))[0]
    assert "en argentinas, 9 a 12 de cada 100" in arg and "CEDEARs" not in arg
    assert "supone" not in R.lineas(R.calcular([_p("AAA", 10, 120, 110)], PRE))[0]  # ya tocada: va al precio de hoy
