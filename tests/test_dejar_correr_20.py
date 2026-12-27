"""27/12: CEDEAR que llegó al objetivo de su idea: alarma 20% debajo del máximo, nunca debajo de la compra. Acciones argentinas: como antes."""
from datetime import date, timedelta

import pytest

from mesa.agentes import proyeccion as P, seguimiento_cartera as S

HOY, FECHA, COMPRA = date(2026, 12, 21), "2026-12-01", 100.0
IDEA = {"ticker": "AAA", "origen": "ganadores", "fecha": FECHA, "ref": COMPRA, "objetivo_pct": 12.0, "vence": "2027-01-15"}


def _velas(tramo):
    """Un año quieto cerca de la compra y, desde el 2/12, los cierres de `tramo`."""
    out, d = [], date(2025, 12, 1)
    while d.isoformat() <= FECHA:
        if d.weekday() < 5:
            p = 97 + 3 * ((len(out) % 10) / 10)
            out.append({"fecha": d.isoformat(), "cierre": p, "maximo": p * 1.01, "minimo": p * 0.99, "apertura": p, "volumen": 9000})
        d += timedelta(days=1)
    for p in tramo:
        while d.weekday() > 4: d += timedelta(days=1)
        out.append({"fecha": d.isoformat(), "cierre": p, "maximo": p, "minimo": p * 0.99, "apertura": p, "volumen": 9000}); d += timedelta(days=1)
    assert out[-1]["fecha"] < HOY.isoformat()
    return out


def _mesa(precio, tramo, grupo="cedears", alarma=None, idea=True, opinion=None, hora="13:00", **pos_):
    pos = {"ticker": "AAA", "cantidad": 50, "precio": COMPRA, "fecha": FECHA, **pos_}
    if alarma:
        pos["alertas"] = [{"tipo": "baja", "nivel": alarma, "moneda": "ARS", "nota": "Stop (lo subiste el 10/12): salir."}]
    t = {"ultimo": precio, "grupo": grupo, "variacion": 0.2, "maximo": precio, "fecha": f"{HOY}T{hora}:00", "cierre_anterior": precio, "volumen": 10000}
    lib, op = [IDEA] if idea else [], {"AAA": opinion or {}}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: _velas(tramo), op, [], {}, {}, None, [], hora=hora, libreta=lib)
    malo = lambda *a: {"a_favor": [], "en_contra": ["MACD", "gráfico"], "puntaje": -2, "accion": "vender_todo", "texto": "", "alarma": 1, "objetivo": 1}
    g, av = S.armar([pos], pr, op, [], lib, {}, {}, HOY, hora, [], {}, analizar_salida=malo)
    return g["AAA"], pr["AAA"], av


def _nivel(g):
    return next((o["nivel"] for o in g["opciones"] if o["accion"] == "subir_stop"), None)


def test_al_llegar_la_alarma_va_a_la_compra_y_no_pegada():
    g, x, _ = _mesa(113, [104, 108, 113])
    assert x["toco_objetivo"] and g["sugerida"] == "subir_stop" and _nivel(g) == 100


def test_sube_con_el_maximo_cuando_pasa_25():
    g, _, _ = _mesa(148, [110, 125, 150])
    assert _nivel(g) == pytest.approx(120) and g["sugerida"] == "subir_stop"


@pytest.mark.parametrize("precio", [110, 107, 105, 103.5, 101])
def test_volver_debajo_del_objetivo_no_pide_vender(precio):
    """Antes, al devolver la mitad de lo ganado pedía vender o subir la alarma a la mitad."""
    g, _, av = _mesa(precio, [104, 113, 114, 109])
    assert g["sugerida"] in ("mantener", "subir_stop") and not any("VENDER" in a["ticker"] for a in av)
    assert _nivel(g) in (None, 100)


def test_toca_la_alarma_y_avisa_vender():
    g, _, av = _mesa(119, [110, 130, 150, 125])
    assert g["sugerida"] == "vender_todo" and "VENDER" in av[0]["ticker"] and "dejar correr" in av[0]["texto"]
    g, _, av = _mesa(99.5, [104, 113, 104])
    assert g["sugerida"] == "vender_todo" and av


def test_nunca_baja_una_alarma_ya_puesta():
    g, x, _ = _mesa(114, [104, 113, 115], alarma=106)
    assert g["piso"] == 106 and _nivel(g) is None and g["sugerida"] == "mantener"
    g, _, _ = _mesa(105.5, [104, 113, 115], alarma=106)
    assert g["sugerida"] == "vender_todo"
    g, _, _ = _mesa(148, [110, 150], alarma=106)
    assert _nivel(g) == pytest.approx(120)


def test_con_la_mesa_en_contra_tampoco_baja_la_alarma():
    g, _, _ = _mesa(114, [104, 113, 115], alarma=106, opinion={"veredicto": "en contra", "a_favor": [], "en_contra": ["Técnico"]})
    assert _nivel(g) is None or _nivel(g) >= 106


def test_solo_un_pico_del_dia_no_cuenta_como_llegar():
    v = _velas([104, 106, 105]); v[-2]["maximo"] = 113
    pos = {"ticker": "AAA", "cantidad": 50, "precio": COMPRA, "fecha": FECHA}
    t = {"ultimo": 105, "grupo": "cedears", "maximo": 105, "variacion": 0, "volumen": 1}
    assert "toco_objetivo" not in P.para_cartera([pos], lambda k: t, lambda k: v, {}, [], {}, {}, None, [], hora="13:00", libreta=[IDEA])["AAA"]


def test_argentinas_sin_idea_y_antes_del_objetivo_siguen_igual():
    g, x, _ = _mesa(113, [104, 108, 113], grupo="acciones")
    assert "toco_objetivo" not in x and _nivel(g) == pytest.approx(108.64)   # objetivo 112 menos 3%
    assert "toco_objetivo" not in _mesa(113, [104, 108, 113], idea=False)[1]
    g, x, _ = _mesa(108, [104, 107])
    assert "toco_objetivo" not in x and _nivel(g) == pytest.approx(104)      # la mitad de lo ganado


def test_antes_de_las_11_no_avisa_vender():
    assert not _mesa(99, [104, 113, 104], hora="10:35")[2]


def test_posicion_a_meses_sigue_con_su_plan():
    assert "toco_objetivo" not in _mesa(105, [104, 113, 109], vence="2027-03-15")[1]


def test_si_la_perforo_hace_rato_no_grita_vender_de_golpe():
    g, x, _ = _mesa(92, [104, 113, 104, 95, 94, 93])
    assert "toco_objetivo" not in x and "dejar correr" not in (g["por_que"] or "")
    assert _mesa(98, [104, 113, 104, 99])[0]["sugerida"] == "vender_todo"   # recién perforada: sí avisa
