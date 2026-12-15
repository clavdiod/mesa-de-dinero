import numpy as np

from mesa.agentes import colas


def _precios(r):
    return list(100 * np.exp(np.cumsum(np.r_[0, r])))


def test_gpd_recupera_parametros():
    rng = np.random.default_rng(1)
    for xi, beta in [(0.0, 1.0), (0.3, 0.5)]:
        x = colas.gpd_cuantil(rng.random(20000), xi, beta)
        xi_e, beta_e = colas.ajustar_gpd(x)
        assert abs(xi_e - xi) < 0.06 and abs(beta_e - beta) / beta < 0.08


def test_cola_pesada_da_mas_riesgo_que_normal():
    rng = np.random.default_rng(2)
    normal = rng.normal(0, 0.02, 400)
    pesada = rng.standard_t(3, 400) * 0.02 / np.sqrt(3)  # misma volatilidad, colas más gordas
    a, b = colas.analizar("N", _precios(normal), 5000), colas.analizar("P", _precios(pesada), 5000)
    assert b["xi_bajas"] > a["xi_bajas"]
    assert b["peor_dia_1_en_100"] >= b["peor_dia_segun_normal"] * 0.95


def test_mas_volatil_mas_riesgo_y_menos_tamano():
    rng = np.random.default_rng(3)
    calmo, nervioso = rng.normal(0, 0.01, 300), rng.normal(0, 0.035, 300)
    a, b = colas.analizar("C", _precios(calmo), 5000), colas.analizar("V", _precios(nervioso), 5000)
    assert b["p_toca_menos8_20r"] > a["p_toca_menos8_20r"]
    assert b["tamano_max_pct_capital"] < a["tamano_max_pct_capital"]
    assert b["ruido_10r"] > a["ruido_10r"]


def test_pocos_datos_no_opina():
    assert colas.analizar("X", [100, 101, 102] * 10) is None


def test_historia_calibrada_con_datos_conocidos():
    rng = np.random.default_rng(4)
    r = rng.standard_t(4, 900) * 0.022 / np.sqrt(2)
    res = colas.resumen_historia(colas.probar_historia(_precios(r), paso=10, caminos=1500))
    assert res["casos"] > 50
    assert res["dias_peores_que_var99_evt"] < 4  # ideal 1%
