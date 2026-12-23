from mesa.agentes import ganancia12m as G, panico_historia as PH


def _x(s, e, f, v): return {"start": s, "end": e, "filed": f, "val": v}


def _empresa(k=1.0, n25=100, n26=100):
    """Año calendario; el cuarto trimestre no se publica por separado (lo normal en la SEC)."""
    eps = [_x("2024-01-01", "2024-12-31", "2025-02-10", 8.0),
           _x("2025-01-01", "2025-03-31", "2025-05-01", 2.0), _x("2025-04-01", "2025-06-30", "2025-08-01", 2.0), _x("2025-07-01", "2025-09-30", "2025-11-01", 2.0),
           _x("2025-01-01", "2025-06-30", "2025-08-01", 4.0), _x("2025-01-01", "2025-09-30", "2025-11-01", 6.0),
           _x("2025-01-01", "2025-12-31", "2026-02-10", 1.0),  # cuarto trimestre: -5
           _x("2026-01-01", "2026-03-31", "2026-05-01", 3.0 * k)]
    ni = [{**x, "val": x["val"] * (100 if x["end"] < "2026-02" else 100 / k)} for x in eps]
    ac = [_x("2025-01-01", "2025-03-31", "2025-05-01", n25), _x("2026-01-01", "2026-03-31", "2026-05-01", n26)]
    return {"EarningsPerShareDiluted": {"units": {"USD/shares": eps}}, "NetIncomeLoss": {"units": {"USD": ni}},
            "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": ac}}}


def test_no_saltea_el_cuarto_trimestre():
    r = G.calcular(_empresa(), "2026-06-01")
    assert r["al"] == "2026-03-31" and r["eps"] == 1.0 + 3.0 - 2.0 and not r["desdobla"]  # sumando 4 sueltos daba 9
    assert G.calcular(_empresa(), "2026-03-01")["eps"] == 1.0  # con lo publicado hasta ese día


def test_desdoblamiento_10_a_1():
    r = G.calcular(_empresa(k=0.1, n26=1000), "2026-06-01")
    assert r["desdobla"] and abs(r["eps"] - 0.2) < 1e-6  # (100 + 300 - 200) / 1000


def test_trimestres_salteados_no_se_suman():
    g = _empresa()
    g["EarningsPerShareDiluted"]["units"]["USD/shares"] = [x for x in g["EarningsPerShareDiluted"]["units"]["USD/shares"] if G._dias(x["start"], x["end"]) < 100]
    assert G.calcular(g, "2026-03-01") is None


def test_panico_usa_la_misma_cuenta():
    j = {"facts": {"us-gaap": _empresa()}}
    j["facts"]["us-gaap"]["EarningsPerShareDiluted"]["units"]["USD/shares"][-2]["val"] = -5.0  # cuarto trimestre muy malo: el año da pérdida
    s = PH.hechos_sec(j)
    assert PH.estado_empresa(s, "2026-05-10")["pierde"] is True
    assert PH.estado_empresa(s, "2025-04-10")["pierde"] is False


def test_sin_dato_antes_que_uno_viejo():
    assert G.calcular(_empresa(), "2026-08-01") is not None  # 123 días
    assert G.calcular(_empresa(), "2027-06-01") is None


def test_si_la_ganancia_por_accion_quedo_vieja_usa_la_total():
    g = _empresa(n25=10e6, n26=10e6)
    e = g["EarningsPerShareDiluted"]["units"]["USD/shares"]
    g["EarningsPerShareDiluted"]["units"]["USD/shares"] = e[:-1]  # falta el último trimestre por acción
    for x in g["NetIncomeLoss"]["units"]["USD"]: x["val"] *= 1e5
    r = G.calcular(g, "2026-06-01")
    assert r["al"] == "2026-03-31" and abs(r["eps"] - 2.0) < 1e-6


def test_desdoblamiento_despues_del_balance():
    from mesa.agentes import fundamentos as fu
    f = {"eps_12m": 125.6, "fcf_accion": 80.0, "pub": "2026-11-05"}
    sp = [("2025-01-10", 2.0), ("2026-11-20", 8.0)]
    assert fu.ajustar_desdoblamiento(f, sp) and f["eps_12m"] == 15.7 and f["fcf_accion"] == 10.0
    assert not fu.ajustar_desdoblamiento(f, sp) and f["eps_12m"] == 15.7  # no lo aplica dos veces


def test_actualizar_guarda_todo_coherente(monkeypatch):
    from datetime import date
    from mesa.agentes import fundamentos as fu
    class A(dict):
        def put(self, k, v): self[k] = v
    a = A()
    monkeypatch.setattr(fu, "_ciks", lambda: {"SNDK": "1"})
    monkeypatch.setattr(fu, "base_sec", lambda c: {"eps_12m": 80.0, "pub": "2026-11-05", "al": "2026-10-02", "crec": 0.5})
    monkeypatch.setattr(fu, "yahoo_varios", lambda ts: {t: {"precio": 100.0} for t in ts})
    monkeypatch.setattr(fu, "desdoblamientos", lambda t: [("2026-11-20", 8.0)])
    for _ in range(2):
        r = fu.actualizar(a, ["SNDK"], date(2026, 12, 23))["SNDK"]
        assert r["pe"] == 10.0 and r["eps_12m"] == 10.0 and r["peg"] == 0.2
        a[fu.CLAVE]["SNDK"].pop("pub")  # guardada con la cuenta vieja hoy mismo: se rehace igual
