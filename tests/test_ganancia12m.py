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
    r = G.calcular(_empresa())
    assert r["al"] == "2026-03-31" and r["eps"] == 1.0 + 3.0 - 2.0 and not r["desdobla"]  # sumando 4 sueltos daba 9
    assert G.calcular(_empresa(), "2026-03-01")["eps"] == 1.0  # con lo publicado hasta ese día


def test_desdoblamiento_10_a_1():
    r = G.calcular(_empresa(k=0.1, n26=1000))
    assert r["desdobla"] and abs(r["eps"] - 0.2) < 1e-6  # (100 + 300 - 200) / 1000


def test_trimestres_salteados_no_se_suman():
    g = _empresa()
    g["EarningsPerShareDiluted"]["units"]["USD/shares"] = [x for x in g["EarningsPerShareDiluted"]["units"]["USD/shares"] if G._dias(x["start"], x["end"]) < 100]
    assert G.calcular(g) is None


def test_panico_usa_la_misma_cuenta():
    j = {"facts": {"us-gaap": _empresa()}}
    j["facts"]["us-gaap"]["EarningsPerShareDiluted"]["units"]["USD/shares"][-2]["val"] = -5.0  # cuarto trimestre muy malo: el año da pérdida
    s = PH.hechos_sec(j)
    assert PH.estado_empresa(s, "2026-05-10")["pierde"] is True
    assert PH.estado_empresa(s, "2026-01-10")["pierde"] is False


def test_sin_dato_antes_que_uno_viejo():
    assert G.calcular(_empresa(), "2026-08-01") is not None
    assert G.calcular(_empresa(), "2027-06-01") is None


def test_si_la_ganancia_por_accion_quedo_vieja_usa_la_total():
    g = _empresa(n25=10e6, n26=10e6)
    e = g["EarningsPerShareDiluted"]["units"]["USD/shares"]
    g["EarningsPerShareDiluted"]["units"]["USD/shares"] = e[:-1]  # falta el último trimestre por acción
    for x in g["NetIncomeLoss"]["units"]["USD"]: x["val"] *= 1e5
    r = G.calcular(g)
    assert r["al"] == "2026-03-31" and abs(r["eps"] - 2.0) < 1e-6
