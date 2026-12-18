"""18/12: ranking del dólar MEP por papel (comprar en pesos, vender la línea D)."""
from mesa.agentes import dolar_mep as dm

CFG = {"comision_pct": 0.5, "top": 8, "ejemplo_ars": 1_000_000, "desvio_max_pct": 6.0, "monto_min_usd": 1000}


def t(s, ultimo, compra=None, venta=None, vol=100000):
    return {"simbolo": s, "ultimo": ultimo, "compra": compra, "venta": venta, "volumen": vol}


def test_ordena_de_mas_barato_a_mas_caro_con_puntas_y_comision():
    bonos = [t("AL30", 85000, 84900, 85100), t("AL30D", 60, 59.9, 60.1),
             t("GD30", 86000, 85900, 86100), t("GD30D", 61, 60.9, 61.1)]
    ced = [t("AAPL", 29000, 28950, 29050), t("AAPLD", 20.5, 20.45, 20.55),
           t("AAPLC", 20.4, 20.3, 20.5)]  # la línea C (cable) no cuenta para MEP
    r = dm.calcular([("bono", bonos), ("cedear", ced)], cfg=CFG)
    tk = [f["ticker"] for f in r["filas"]]
    assert set(tk) == {"AL30", "GD30", "AAPL"} and "AAPLD" not in tk and "AAPLC" not in tk
    netos = [f["tc_neto"] for f in r["filas"]]
    assert netos == sorted(netos)
    al = next(f for f in r["filas"] if f["ticker"] == "AL30")
    assert al["tc"] == round(85100 / 59.9, 2)  # compra a la punta vendedora en pesos, vende a la compradora en dólares
    assert al["tc_neto"] == round(85100 * 1.005 / (59.9 * 0.995), 2)
    assert r["filas"][0]["vs_mejor_pct"] == 0 and r["filas"][-1]["vs_mejor_pct"] > 0


def test_ejemplo_bono_cada_100_nominales():
    bonos = [t("AL30", 85000, 84900, 85000), t("AL30D", 60, 60, 60.1)]
    f = dm.calcular([("bono", bonos)], cfg={**CFG, "comision_pct": 0.0})["filas"][0]
    e = f["ejemplo"]
    assert e["nominales"] == 1176 and e["dolares_enteros"] == round(1176 * 0.60, 2)  # $1.000.000 / $850 por nominal
    assert e["dolares"] == round(1_000_000 / f["tc_neto"], 2)
    assert e["pesos"] <= 1_000_000


def test_on_linea_O_y_D():
    ons = [t("YMCXO", 140000, 139000, 140000), t("YMCXD", 100, 99.5, 100.5)]
    f = dm.calcular([("on", ons)], cfg=CFG)["filas"]
    assert [x["ticker"] for x in f] == ["YMCXO"] and f[0]["ticker_usd"] == "YMCXD"


def test_descarta_precios_viejos_y_sin_operar():
    bonos = [t(f"B{i}", 1400 * 100, 1399 * 100, 1400 * 100) for i in range(5)]
    bonos += [t(f"B{i}D", 100, 100, 100.2) for i in range(5)]
    bonos += [t("VIEJO", 1100 * 100, None, None), t("VIEJOD", 100, None, None)]          # tc 1.100: lejos de la mediana
    bonos += [t("QUIETO", 1400 * 100, None, None, vol=0), t("QUIETOD", 100, None, None)]  # sin puntas ni operaciones
    r = dm.calcular([("bono", bonos)], cfg=CFG)
    tk = {f["ticker"] for f in r["filas"]}
    assert "VIEJO" not in tk and "QUIETO" not in tk and len(tk) == 5 and r["descartados"] == 1


def test_top_8_y_texto():
    bonos = []
    for i in range(12):
        bonos += [t(f"X{i}", (1400 + i) * 100, None, (1400 + i) * 100), t(f"X{i}D", 100, 100, None)]
    r = dm.calcular([("bono", bonos)], cfg=CFG)
    assert len(r["filas"]) == 8 and r["filas"][0]["ticker"] == "X0" and r["filas"][-1]["ticker"] == "X7"
    assert "X0" in r["texto"] and "X7" in r["texto"] and "US$" in r["texto"]


def test_vacio():
    assert dm.calcular([], cfg=CFG)["filas"] == []


def test_dolares_siguen_el_orden_del_precio():
    """18/12 (Clau): QQQ era el dólar más barato pero mostraba menos dólares (CEDEARs enteros de $57.000)."""
    ced = [t("QQQ", 57000, 56900, 57000), t("QQQD", 34.1, 34.08, 34.2), t("KO", 20000, 19990, 20000), t("KOD", 11.9, 11.95, 12)]
    f = dm.calcular([("cedear", ced)], cfg=CFG)["filas"]
    assert [x["ejemplo"]["dolares"] for x in f] == sorted((x["ejemplo"]["dolares"] for x in f), reverse=True)
    q = next(x for x in f if x["ticker"] == "QQQ")["ejemplo"]
    assert q["sobra_ars"] > 10000 and q["dolares_enteros"] < q["dolares"]
