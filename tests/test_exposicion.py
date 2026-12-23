"""23/12: exposición a Argentina. Informa: no puede cambiar una propuesta. Datos inventados."""
from types import SimpleNamespace

import pytest

from mesa.agentes import entrenador, exposicion as X

T = {"GGAL": {"ultimo": 100, "grupo": "acciones"}, "KO": {"ultimo": 100, "grupo": "cedears"}, "VIST": {"ultimo": 100, "grupo": "cedears"},
     "AL30": {"ultimo": 10000, "grupo": "soberanos"}, "AL30D": {"ultimo": 50, "grupo": "soberanos"}}


def ctx(mep=1000, t=T):
    return SimpleNamespace(titulo=lambda tk: t.get(tk), extra={"mep_al30": mep}, dolares={})


def pos(**k):
    return [{"ticker": a, "cantidad": q} for a, q in k.items()]


def test_vista_es_argentina_y_bonos_aparte():
    x = X.calcular(ctx(), pos(GGAL=3, VIST=2, KO=4, AL30=1))   # bono: 1 x 10000 / 100 = 100
    assert (x["pct"], x["bonos_pct"], x["alerta"], x["faltan"]) == (50.0, 10.0, False, 0)


def test_bono_en_dolares_y_sin_mep():
    x = X.calcular(ctx(), pos(GGAL=5, AL30D=1))                # 50 x 0,01 x 1000 = 500
    assert x["pct"] == 50.0 and x["bonos_pct"] == 50.0
    y = X.calcular(ctx(mep=0), pos(GGAL=5, AL30D=1))
    assert y["faltan"] == 1 and "Sin contar 1 papel sin precio" in X.texto(y)


def test_sin_precio_usa_la_foto_pero_no_adivina_la_linea_en_dolares():
    foto = {"PAMP": [100, 0, None, None, "acciones"], "PAMPD": [1, 0, None, None, "acciones"]}
    x = X.calcular(ctx(), pos(KO=1, PAMP=1, PAMPD=1), foto)
    assert x["pct"] == 50.0 and x["faltan"] == 1
    assert X.calcular(ctx(), []) is None and X.calcular(ctx(), pos(NADA=3)) is None


@pytest.mark.parametrize("tk,despues,alerta", [("GGAL", 75.0, True), ("VIST", 75.0, True), ("KO", 25.0, False), ("AL30", 25.0, False)])
def test_propuesta(tk, despues, alerta):
    x = X.calcular(ctx(), pos(GGAL=5, KO=5))
    p = {"ticker": tk, "cantidad_sugerida": 10, "plan": {"entrada": T[tk]["ultimo"]}, "decision": "pendiente"}
    n = X.anotar(ctx(), p, x)
    assert n["exposicion"]["despues"] == despues and n["exposicion"]["alerta"] is alerta
    assert {k: v for k, v in n.items() if k != "exposicion"} == p     # no toca cantidad, plan ni decisión


def test_propuesta_sin_datos_queda_igual():
    p = {"ticker": "GGAL", "cantidad_sugerida": None, "plan": {"entrada": 100}}
    assert X.anotar(ctx(), p, X.calcular(ctx(), pos(KO=1))) == p and X.anotar(ctx(), p, None) == p


def test_entrenador_muestra_y_nota_el_salto():
    x = X.calcular(ctx(), pos(GGAL=7, KO=3))
    e = entrenador.armar([], [], lambda t: [], lambda t: None, "2026-12-23", {"exposicion_dias": [["2026-12-01", 40.0]]}, None, x)
    assert "70% de lo invertido" in e["lineas_exposicion"][0] and "No es motivo para vender" in e["lineas_exposicion"][0]
    assert "de 40% a 70%" in e["lineas_exposicion"][1] and e["exposicion_dias"][-1] == ["2026-12-23", 70.0]
    assert any("70%" in t for t in entrenador.lineas_semana(e, "2026-12-21"))
    e2 = entrenador.armar([], [], lambda t: [], lambda t: None, "2026-12-23", e, None, x)
    assert len(e2["exposicion_dias"]) == 2                             # una sola marca por día


def test_dia_con_faltantes_no_se_guarda():
    x = X.calcular(ctx(), pos(GGAL=7, NADA=3))
    assert X.seguir(x, [["2026-12-01", 40.0]], "2026-12-23")[0] == [["2026-12-01", 40.0]]


def test_no_imprime_la_cartera(capsys):
    x = X.calcular(ctx(), pos(GGAL=7, KO=3))
    X.anotar(ctx(), {"ticker": "GGAL", "cantidad_sugerida": 1, "plan": {"entrada": 100}}, x)
    X.seguir(x, [], "2026-12-23")
    assert capsys.readouterr().out == ""
