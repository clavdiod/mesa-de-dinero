"""23/12: Entrenador (cómo se opera): seguimiento de ventas, hábitos y datos para el equipo. Datos inventados."""
from datetime import date, timedelta

from mesa.agentes import debate_cartera, entrenador as E


def velas(precios, desde=date(2026, 6, 1)):
    out, d = [], desde
    for p in precios:
        while d.weekday() > 4:
            d += timedelta(days=1)
        out.append({"fecha": d.isoformat(), "cierre": float(p)})
        d += timedelta(days=1)
    return out


def op(tk, f, precio, compra, fc=None, q=10):
    return {"ticker": tk, "fecha": f, "cantidad": q, "precio": precio, "compra": compra, "fecha_compra": fc}


def pos(tk="AAA", precio=100, cant=10, alarma=92, fecha="2026-12-01"):
    return {"ticker": tk, "precio": precio, "cantidad": cant, "fecha": fecha, "alertas": [{"tipo": "baja", "nivel": alarma}] if alarma else []}


def test_seguimiento_20_y_60():
    v = velas([100] * 11 + [100 + i for i in range(1, 71)])
    o = E.juntar([op("AAA", v[10]["fecha"], 100, 90, v[3]["fecha"])])[0]
    s = E.seguir_venta(o, v, 175)
    assert (s["a20"], s["a60"], s["hoy"], s["ruedas"], s["ruedas_tenida"]) == (20.0, 60.0, 75.0, 70, 7)
    assert s["resultado_pct"] == 11.11


def test_pocas_ruedas_y_otra_escala():
    v = velas([100] * 15)
    s = E.seguir_venta(E.juntar([op("AAA", v[10]["fecha"], 100, 90)])[0], v)
    assert s["a20"] is None and s["ruedas"] == 4 and s["hoy"] == 0.0
    assert E.seguir_venta(E.juntar([op("AAA", v[10]["fecha"], 1000, 900)])[0], v)["hoy"] is None  # split: no se compara
    assert E.seguir_venta(E.juntar([op("AAA", v[10]["fecha"], 100, 90)])[0], [])["hoy"] is None


def test_parciales_se_juntan_y_basura_no_rompe():
    x = E.juntar([op("AAA", "2026-07-01", 100, 90, q=10), op("AAA", "2026-07-01", 110, 90, q=30), "x", {"ticker": "B"}, None])
    assert len(x) == 1 and x[0]["precio"] == 107.5 and x[0]["cantidad"] == 40
    assert E.juntar(None) == [] and E.juntar({}) == []


def test_alarma_bajada_sacada_y_subida():
    f = lambda **k: E.foto([pos(**k)])
    assert [x["tipo"] for x in E.cambios(f(), f(alarma=85), "2026-12-23")] == ["alarma_bajada"]
    assert [x["tipo"] for x in E.cambios(f(), f(alarma=None), "2026-12-23")] == ["alarma_sacada"]
    assert E.cambios(f(), f(alarma=97), "2026-12-23") == []
    assert E.cambios(f(), f(precio=10, alarma=9.2, cant=100), "2026-12-23") == []  # split 10:1
    assert E.cambios(f(), f(alarma=80, fecha="2026-12-20"), "2026-12-23") == []  # otra compra
    assert E.cambios(None, f(), "2026-12-23") == []  # primera ronda


def test_promediar_a_la_baja():
    assert [x["tipo"] for x in E.cambios(E.foto([pos()]), E.foto([pos(precio=95, cant=20)]), "2026-12-23")] == ["promedio_baja"]
    assert E.cambios(E.foto([pos()]), E.foto([pos(precio=105, cant=20)]), "2026-12-23") == []


def test_aviso_no_se_repite_y_vence():
    e = E.armar([], [pos()], lambda t: [], lambda t: None, "2026-12-22")
    e = E.armar([], [pos(alarma=85)], lambda t: [], lambda t: None, "2026-12-23", e)
    e = E.armar([], [pos(alarma=85)], lambda t: [], lambda t: None, "2026-12-23", e)
    assert len(e["avisos"]) == 1
    assert E.armar([], [pos(alarma=85)], lambda t: [], lambda t: None, "2027-02-10", e)["avisos"] == []


def test_resumen_necesita_casos():
    v = velas([100] * 11 + [110] * 30)
    ops = [op(f"T{i}", v[10]["fecha"], 100, 90, v[8]["fecha"]) for i in range(4)]
    r = E.armar(ops, [], lambda t: v, lambda t: None, "2026-12-23")["resumen"]
    assert r["media_20"] == 10.0 and any("no saco conclusiones" in x for x in r["lineas"])
    r = E.armar(ops + [op("T9", v[10]["fecha"], 100, 120, v[1]["fecha"])], [], lambda t: v, lambda t: None, "2026-12-23")["resumen"]
    assert any("antes de tiempo" in x for x in r["lineas"])
    assert r["rapidas"] == 4 and r["pasadas_de_tope"] == 1


def test_debate_recibe_conducta_pero_no_pesa():
    v = velas([100] * 11 + [110] * 30)
    e = E.armar([op("AAA", v[10]["fecha"], 100, 90)], [], lambda t: v, lambda t: None, "2026-12-23")
    con, sin = debate_cartera.expediente("AAA", None, {"entrenador": e}, None), debate_cartera.expediente("AAA", None, {}, None)
    assert "+10,0%" in con["conducta_del_inversor"][0] and "conducta_del_inversor" not in sin
    assert debate_cartera.por_reglas(con) == debate_cartera.por_reglas(sin)


def test_vacio():
    e = E.armar(None, None, lambda t: [], lambda t: None, "2026-12-23")
    assert e["ventas"] == [] and e["resumen"]["lineas"] == [] and E.dato(None, "AAA") == [] and E.lineas_semana(None, "2026-12-21") == []


def _pend(prev, sug, precio, hoy, cant=10, vs=None):
    return E.armar([], [pos(cant=cant)], lambda t: vs or [], lambda t: precio, hoy, prev, {"AAA": {"sugerida": sug}} if sug else {})


def test_venta_sugerida_sin_decidir():
    e = _pend(None, "vender_todo", 100, "2026-12-21")
    assert e["pendientes"][0]["ruedas"] == 0 and e["lineas_pendientes"] == []  # el mismo día ya avisó la mesa
    vs = [{"fecha": "2026-12-21", "cierre": 100}, {"fecha": "2026-12-22", "cierre": 98}]
    e = _pend(e, "vender_todo", 95, "2026-12-23", vs=vs)
    assert e["pendientes"][0]["ruedas"] == 2 and "-5,0% en 2 ruedas" in e["lineas_pendientes"][0] and "21/12" in e["lineas_pendientes"][0]
    assert _pend(e, None, 95, "2026-12-23")["pendientes"][0]["desde"] == "2026-12-21"  # ronda sin revisión: no se pierde
    v = _pend(e, "vender_todo", 95, "2026-12-23", cant=4)["pendientes"][0]
    assert v["desde"] == "2026-12-23" and v["ruedas"] == 0  # vendió una parte
    f = _pend(e, "mantener", 104, "2026-12-28")
    assert f["pendientes"] == [] and f["esperas"][0]["va_pct"] == 4.0
    assert E.armar([], [], lambda t: [], lambda t: None, "2026-12-28", e, {})["pendientes"] == []  # vendió todo


def test_balance_de_esperas_con_casos():
    es = [{"ticker": "A", "desde": "2026-12-01", "hasta": "2026-12-05", "va_pct": x} for x in (5, -3, -4, -6, 2)]
    assert E.lineas_pendientes([], es[:4]) == [] and "en 2 te convino" in E.lineas_pendientes([], es)[0]
