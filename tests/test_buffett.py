"""02/12 (Clau: "incorporá los libros de Warren Buffett más importantes"): el analista 🎩 Buffett."""
from datetime import date

from mesa.agentes import biblioteca as B
from mesa.agentes import revision_manana as rm

HOY = date(2026, 12, 2)


def _serie(vals, desde=2016):
    """Años fiscales que terminan el 31/12 y se publican en febrero del año siguiente."""
    return [(f"{desde + i}-12-31", f"{desde + i + 1}-02-15", float(v)) for i, v in enumerate(vals)]


def _inst(vals, desde=2016):
    return [(f"{desde + i}-12-31", f"{desde + i + 1}-02-15", float(v)) for i, v in enumerate(vals)]


def _con_foso():
    """Una empresa tipo marca de consumo: margen bruto 60%, gastos bajos, sin deuda que la ahogue, gana cada vez más."""
    gan = [100, 110, 120, 130, 140, 150, 165, 180, 200, 220]
    ventas = [400, 430, 460, 500, 540, 580, 620, 670, 720, 780]
    return {"ganancia": _serie(gan), "ventas": _serie(ventas), "bruto": _serie([v * 0.6 for v in ventas]),
            "gastos_adm": _serie([v * 0.6 * 0.25 for v in ventas]), "ebit": _serie([g * 1.4 for g in gan]),
            "intereses": _serie([5] * 10), "amortizacion": _serie([30] * 10), "capex": _serie([40] * 10),
            "patrimonio": _inst([600] * 10), "acciones": _inst([100] * 10), "deuda_lp": _inst([300] * 10),
            "act_corr": _inst([500] * 10), "pas_corr": _inst([250] * 10)}


def _sin_foso():
    """Una fabricante que compite por precio: margen bruto 15%, mucha deuda y mucha inversión, ganancia irregular."""
    gan = [50, -20, 30, 60, -10, 40, 20, 35, 25, 30]
    ventas = [1000] * 10
    return {"ganancia": _serie(gan), "ventas": _serie(ventas), "costo": _serie([850] * 10),
            "gastos_adm": _serie([100] * 10), "ebit": _serie([60] * 10), "intereses": _serie([30] * 10),
            "amortizacion": _serie([40] * 10), "capex": _serie([80] * 10), "patrimonio": _inst([800] * 10),
            "acciones": _inst([100] * 10), "deuda_lp": _inst([900] * 10), "act_corr": _inst([400] * 10), "pas_corr": _inst([380] * 10)}


def test_empresa_con_foso():
    q = B.evaluar_buffett(_con_foso(), precio=40.0, tasa_bono=4.3)
    assert q["evaluadas"] == 8 and q["cumple"] == 8 and q["foso"]
    assert q["margen_bruto_pct"] == 60 and q["rinde_duenio"] > 4.3  # (200+30-40) / 4000 ≈ 4,8%
    assert q["margen_pct"] is not None and q["margen_pct"] > 0
    f = B.frase_buffett(q)
    assert "8 de 8 señales de ventaja duradera → tiene foso" in f and "le gana al bono" in f and "no decide una compra ni una venta" in f
    assert "Historia: la calidad a buen precio" in f  # 23/12: prueba corregida y extendida


def test_empresa_sin_foso():
    q = B.evaluar_buffett(_sin_foso(), precio=30.0)
    assert not q["foso"] and q["cumple"] <= 2
    assert not q["senales"]["margen_bruto"] and not q["senales"]["deuda"] and not q["senales"]["ganancia_pareja"]
    assert q["margen_bruto_pct"] == 15  # sale de ventas - costo
    assert "sin ventaja duradera clara" in B.resumen_buffett(q)


def test_solo_lo_publicado_hasta_la_fecha():
    q = B.evaluar_buffett(_con_foso(), precio=40.0, hasta="2021-03-01")  # 5 años publicados (2016-2020)
    assert q["al"] == "2020-12-31" and q["senales"]["ganancia_pareja"]
    assert B.evaluar_buffett(_con_foso(), precio=40.0, hasta="2018-03-01") is None  # 2 años: muy poco


def test_banco_no_se_juzga_por_margenes():
    s = _con_foso()
    s["act_corr"], s["pas_corr"] = [], []  # los bancos no separan activo y pasivo corriente
    q = B.evaluar_buffett(s, precio=40.0)
    assert q["financiera"] and "margen_bruto" not in q["senales"] and "deuda" not in q["senales"] and not q["foso"]
    assert "banco o financiera" in B.frase_buffett(q)


def test_cara_y_margen_de_seguridad():
    barata = B.evaluar_buffett(_con_foso(), precio=15.0)
    cara = B.evaluar_buffett(_con_foso(), precio=200.0)
    assert barata["margen_pct"] >= 25 and "barata según la fórmula" in B.resumen_buffett(barata)
    assert cara["margen_pct"] < 0 and "cara" in B.resumen_buffett(cara)


def test_libros_de_buffett_en_la_biblioteca():
    titulos = " ".join(lb["titulo"] for lb in B.libros())
    for t in ("cartas de Buffett", "estados contables", "Buffettología", "Security Analysis", "Common Stocks", "The Snowball", "Buffett and Munger Unscripted"):
        assert t in titulos
    ideas = [i for lb in B.libros() for i in lb.get("ideas") or []]
    assert all(i.get("idea") and i.get("en_criollo") and i.get("en_la_mesa") for i in ideas)


def test_de_lleva_la_frase_de_buffett(almacen):
    q = B.evaluar_buffett(_con_foso(), precio=40.0)
    almacen.put(B.CLAVE, {"KO": {"sec_fecha": HOY.isoformat(), "buffett": q, "frase_buffett": B.frase_buffett(q)}})
    assert "🎩 Buffett" in B.de(almacen, "KOD") and B.buffett_de(almacen, "KO")["foso"]


def test_revision_de_la_manana_muestra_buffett_sin_cambiar_la_accion():
    q = B.evaluar_buffett(_sin_foso(), precio=30.0)
    est = {"precios": {"KO": {"ultimo": 20000, "grupo": "cedears"}}}
    c = {"ticker": "KO", "precio": 19000, "alertas": [{"tipo": "baja", "nivel": 17000}]}
    inf = rm.armar([c], est, HOY, extras={"KO": {"buffett": q}})
    l = inf["lineas"][0]
    assert "MANTENER" in l and "🎩 Buffett: sin ventaja duradera clara" in l and "VENDER" not in l
    p = inf["papeles"][0]
    assert p["buffett_foso"] is False and p["buffett"].startswith("🎩 Buffett")
    # y en la lista para entrar
    inf = rm.armar([c], est, HOY, lista=[{"ticker": "MSFT"}], extras={"MSFT": {"buffett": B.evaluar_buffett(_con_foso(), 40.0)}})
    assert "🎩 Buffett: con ventaja duradera (8/8)" in inf["lineas"][-1]


def test_libros_de_decisiones_en_la_biblioteca():
    """07/12 (Clau): Principios de Ray Dalio."""
    lb = next(lb for lb in B.libros() if "Principles" in lb["titulo"])
    assert "Dalio" in lb["autor"] and any(i["clave"] == "error_a_regla" for i in lb["ideas"])
    assert B.leccion(["ciclo"], 0)  # sus situaciones entran en la lección de la semana


def test_the_outsiders_en_la_biblioteca():
    """07/12 (Clau): The Outsiders de Thorndike, asignación del capital."""
    lb = next(lb for lb in B.libros() if lb["titulo"] == "The Outsiders")
    assert "Thorndike" in lb["autor"] and any(i["clave"] == "asignar_el_capital" for i in lb["ideas"])


def test_las_5_reglas_de_dorsey_en_la_biblioteca():
    """07/12 (Clau): Las 5 reglas para invertir con éxito (Pat Dorsey, Morningstar)."""
    lb = next(lb for lb in B.libros() if "Five Rules" in lb["titulo"])
    assert "Dorsey" in lb["autor"] and len(lb["ideas"]) >= 5
