"""21/12: ratios entre pares con bandas móviles (ALUA/TXAR, GD30/AL30, AL30/AL30D...)."""
from datetime import date, timedelta

from mesa.agentes import debate_cartera, ratios as R

C = {"ventana": 20, "desvios": 2.0, "anio": 250, "grafico": 60, "vuelta": 20}


def velas(precios, desde=date(2026, 6, 1)):
    return [{"fecha": (desde + timedelta(days=i)).isoformat(), "cierre": p} for i, p in enumerate(precios)]


def osc(n, base=100.0, amp=1.0):
    return [base + amp * ((-1) ** i) for i in range(n)]


def test_serie_alinea_fechas_y_saca_hoy():
    a = velas([10, 11, 12])
    b = velas([5, 5.5])  # le falta la última rueda
    s = R.serie(a, b)
    assert [r for _, r in s] == [2.0, 2.0]
    assert R.serie(a, velas([5, 5.5, 6]), hoy=a[-1]["fecha"])[-1][0] == a[1]["fecha"]


def test_caro_cuando_el_ratio_pasa_la_banda_de_arriba():
    a, b = velas(osc(60, 100)), velas([50.0] * 60)
    f = R.calcular_par("ALUA", "TXAR", a, b, 110, 50, "acciones", "x", hoy="2026-12-21", c=C)
    assert f["estado"] == "caro" and f["z"] > 2 and f["en_vivo"]
    assert "ALUA está caro contra TXAR" in f["texto"] and "rotar a TXAR" in f["texto"]
    assert f["percentil_anio"] == 100
    assert f["grafico"][-1][0] == "2026-12-21" and len(f["grafico"]) <= 60
    # el segundo papel lo ve al revés
    d = R.dato({"grupos": {"acciones": [f]}}, "TXAR")
    assert d and "TXAR barato contra ALUA" in d[0]


def test_barato_y_normal():
    a, b = velas(osc(60, 100)), velas([50.0] * 60)
    assert R.calcular_par("ALUA", "TXAR", a, b, 90, 50, "acciones", c=C)["estado"] == "barato"
    assert R.calcular_par("ALUA", "TXAR", a, b, 100, 50, "acciones", c=C)["estado"] == "normal"


def test_sin_historia_suficiente():
    f = R.calcular_par("GD30", "AL30", velas([1.0] * 5), velas([1.0] * 5), 1, 1, "bonos", c=C)
    assert f["estado"] == "sin_datos" and f["ruedas"] == 5 and "banda_sup" not in f


def test_precio_en_otra_escala_usa_el_ultimo_cierre():
    a, b = velas(osc(60, 100)), velas([50.0] * 60)
    f = R.calcular_par("AL30", "GD30", a, b, 11000, 50, "bonos", c=C)  # cada 100 contra cada 1
    assert not f["en_vivo"] and f["ratio"] == round(a[-1]["cierre"] / 50, 6)


def test_prueba_vuelta_a_la_media():
    vals = osc(40, 100) + [110, 106, 100, 99] + osc(30, 100)
    p = R.vuelta_a_la_media(vals, 20, 2.0, 20)
    assert p["casos"] >= 1 and p["volvio"] == p["casos"] and p["ruedas_mediana"] <= 3


def test_mep_historia_y_canje():
    al30 = velas([100000.0] * 60)
    al30d = velas([70.0 + 0.2 * ((-1) ** i) for i in range(60)])
    al30c = velas([69.0] * 60)
    vel = {"AL30": al30, "AL30D": al30d, "AL30C": al30c}
    pre = {"AL30": 100000.0, "AL30D": 66.0, "AL30C": 65.0}  # MEP sube a 1.515: caro
    pares = {"dolar": [["AL30", "AL30D", "MEP"], ["AL30D", "AL30C", "Canje"]]}
    r = R.calcular(lambda t: vel.get(t, []), pre.get, "2026-12-21", {**C, "pares": pares})
    h = R.mep_historia(r)
    assert h["estado"] == "caro" and "no es buen momento para comprar dólares" in h["texto"]
    assert h["canje_pct"] > 0 and "cable" in h["canje_texto"]
    assert r["extremos"][0] == "AL30/AL30D"
    # los pares de dólar no se cuentan como dato del papel
    assert R.dato(r, "AL30") == []


def test_debate_recibe_el_dato():
    a, b = velas(osc(60, 100)), velas([50.0] * 60)
    f = R.calcular_par("ALUA", "TXAR", a, b, 110, 50, "acciones", c=C)
    exp = debate_cartera.expediente("ALUA", None, {"ratios": {"grupos": {"acciones": [f]}}}, None)
    assert exp["ratios_con_pares"] and "caro contra TXAR" in exp["ratios_con_pares"][0]


def test_config_trae_los_pares():
    c = R.cfg()
    assert ["ALUA", "TXAR", "Aluminio contra acero"] in c["pares"]["acciones"]
    assert "AL30D" in R.tickers()


def test_cierre_siembra_historia_de_los_pares(almacen, monkeypatch):
    from mesa import cierre
    from mesa.datos import gratis
    from mesa.datos.cache import CacheHistorico
    pedidos = []

    def falso(tipo, tk, precio=None):
        pedidos.append((tipo, tk))
        return velas([10.0] * 30)

    monkeypatch.setattr(gratis, "data912_historial", falso)
    monkeypatch.setattr(R, "tickers", lambda pares=None: ["ALUA", "TXAR", "AL30D"])
    cache = CacheHistorico(almacen)
    cache.agregar("TXAR", velas([5.0] * 30))  # ya tiene: no se pide
    hechos = cierre.sembrar_ratios(cache, {"AL30D": {"grupo": "soberanos", "ultimo": 70}})
    assert hechos == ["ALUA", "AL30D"]
    assert pedidos == [("stocks", "ALUA"), ("bonds", "AL30D")]


def test_data912_historial_lleva_la_escala_al_panel(monkeypatch):
    from mesa.datos import gratis
    monkeypatch.setattr(gratis, "_json", lambda url: [{"date": "2026-12-17", "c": 0.7}, {"date": "2026-12-18", "c": 0.71}])
    v = gratis.data912_historial("bonds", "AL30D", 70.5)  # el panel cotiza cada 100
    assert v[-1]["cierre"] == 71.0 and v[0]["fecha"] == "2026-12-17"
