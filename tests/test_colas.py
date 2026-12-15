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


def test_ficha_en_frio_trae_colas_y_no_cambia_veredicto():
    from mesa.agentes import ficha_frio
    rng = np.random.default_rng(6)
    p = _precios(rng.standard_t(4, 300) * 0.025 / np.sqrt(2))
    velas = [{"cierre": x} for x in p[:-1]]
    pr = p[-1]
    plan = {"entrada": pr, "stop": pr * 0.95, "objetivo": pr * 1.12}
    f = ficha_frio.ficha(velas, pr, plan, {}, [], "acciones")
    c = f["colas"]
    assert c and c["baja_pct"] == 5.0 and c["suba_pct"] == 12.0 and c["stop_en_ruido"]
    assert "📉 Colas" in ficha_frio.texto(f) and "DENTRO del ruido" in ficha_frio.texto(f)
    sin = dict(f); sin.pop("colas")
    assert f["veredicto"] in ("cara", "acompañan", "dudosos", "en contra")


def test_ficha_con_poca_historia_sigue_igual():
    from mesa.agentes import ficha_frio
    p = _precios(np.random.default_rng(7).normal(0, 0.02, 100))
    f = ficha_frio.ficha([{"cierre": x} for x in p[:-1]], p[-1], {"stop": p[-1] * 0.9, "objetivo": p[-1] * 1.2}, {}, [], "acciones")
    assert f["colas"] is None and "Colas" not in ficha_frio.texto(f)


def test_se_puede_guardar_en_json():
    import json
    p = _precios(np.random.default_rng(8).normal(0, 0.02, 300))
    json.dumps(colas.para_ficha(p, np.float64(p[-1]), np.float64(p[-1] * 0.95), np.float64(p[-1] * 1.1)))
    json.dumps(colas.analizar("X", p, 2000))


def _prop(colas_, cant=None, linea=None):
    return {"ticker": "GGAL", "plan": {"entrada": 100, "stop": 95, "objetivo": 115, "vence": "2099-01-01"},
            "ficha_frio": {"veredicto": "acompañan", "colas": colas_}, "cantidad_sugerida": cant, "linea": linea}


def test_auditor_marca_stop_en_ruido_sin_frenar():
    from datetime import date
    from mesa.agentes import auditor
    co = {"baja_pct": 5.0, "suba_pct": 15.0, "p_toca_stop": 45.0, "p_llega_obj": 10.0, "ruido_10r": 7.2,
          "stop_en_ruido": True, "tamano_max_pct": 5.0}
    pasan, hall = auditor.auditar_propuestas([_prop(co, cant=100)], date(2026, 12, 15), capital_ars=100000)
    reglas = {h["regla"] for h in hall}
    assert {"colas_ruido", "colas_stop", "colas_tamano"} <= reglas
    assert len(pasan) == 1 and not any(h["grave"] for h in hall if h["regla"].startswith("colas"))
    assert "7,2%" in " ".join(pasan[0]["auditor"])


def test_auditor_sin_colas_igual_que_antes():
    from datetime import date
    from mesa.agentes import auditor
    pasan, hall = auditor.auditar_propuestas([_prop(None)], date(2026, 12, 15))
    assert len(pasan) == 1 and not any(h["regla"].startswith("colas") for h in hall)


def test_auditor_venta_dentro_del_ruido():
    from datetime import date
    from mesa.agentes import auditor
    p = _precios(np.random.default_rng(9).normal(0, 0.03, 300))
    auditor.FUENTE_VELAS = lambda tk: [{"cierre": x} for x in p]
    try:
        v = {"veredicto": "salir", "motivos_salir": ["tocó la alarma"], "motivos_seguir": []}
        hs = auditor.revisar_salida("GGAL", {"precio": p[-1] / 0.97}, p[-1], v, date(2026, 12, 15))
        assert any(h["regla"] == "colas_venta_ruido" and not h["grave"] for h in hs)
        hs2 = auditor.revisar_salida("GGAL", {"precio": p[-1] / 0.6}, p[-1], v, date(2026, 12, 15))
        assert not any(h["regla"] == "colas_venta_ruido" for h in hs2)
    finally:
        auditor.FUENTE_VELAS = None


def test_para_oficina_cartera_primero():
    import json
    from datetime import date
    from types import SimpleNamespace
    p = _precios(np.random.default_rng(10).normal(0, 0.02, 300))
    velas = [{"cierre": x} for x in p]
    ctx = SimpleNamespace(cache=SimpleNamespace(velas=lambda tk: velas if tk != "NADA" else []),
                          titulo=lambda tk: {"ultimo": p[-1]}, fecha=date(2026, 12, 15), hora="11:30")
    o = colas.para_oficina(ctx, [{"ticker": "ggal"}], [{"ticker": "YPFD"}, {"ticker": "GGAL"}, {"ticker": "NADA"}], 1000)
    assert [f["ticker"] for f in o["filas"]] == ["GGAL", "YPFD"] and o["filas"][0]["de"] == "cartera"
    json.dumps(o)
