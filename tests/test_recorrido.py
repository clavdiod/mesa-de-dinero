"""23/12: el plan de cada posición (ganancia, alarma, objetivo) en el gráfico y para los analistas. Datos inventados."""
from mesa.agentes import debate_cartera, grafico, recorrido as R, veredicto_alarma as va


def pos(**k):
    return {"ticker": "AAA", "precio": 100, "cantidad": 10, "fecha": "2026-12-01",
            "alertas": [{"tipo": "baja", "nivel": 75, "nota": "Alarma de venta"}, {"tipo": "baja", "nivel": 140, "nota": "Stop (lo subiste)"}], **k}


PROY = {"objetivo": 180, "piso": 75, "rango_1m": [130, 174]}


def test_cuentas():
    d = R.medir(pos(), 150, PROY)
    assert (d["ganancia_pct"], d["ganancia"], d["alarma"], d["en_alarma_pct"], d["en_alarma"]) == (50.0, 500, 140, 40.0, 400)
    assert (d["a_alarma_pct"], d["a_objetivo_pct"], d["alarma_origen"], d["tocada"]) == (-6.7, 20.0, "cargada", False)


def test_cerca_solo_si_un_dia_normal_la_toca():
    assert R.medir(pos(), 150, PROY)["alarma_cerca"] is False     # 6,7% abajo contra 5,2% (un día y medio normal)
    assert R.medir(pos(), 143, PROY)["alarma_cerca"] is True
    assert R.medir(pos(), 143, {"objetivo": 180})["alarma_cerca"] is None  # sin rango no se afirma nada


def test_perdiendo_y_tocada():
    d = R.medir(pos(alertas=[{"tipo": "baja", "nivel": 92}]), 90, PROY)
    assert d["ganancia_pct"] == -10.0 and d["en_alarma"] == -80 and d["tocada"]
    assert "ya la tocó" in R.frase(d)


def test_que_alarma_vale():
    assert R.alarma_cargada({"alertas": [{"tipo": "baja", "nivel": 50, "moneda": "USD"}, {"tipo": "sube", "nivel": 200},
                                         {"tipo": "baja", "nivel": 130, "nota": "cerca del piso"}, {"tipo": "baja", "nivel": 80}]}) == 80
    assert R.alarma_cargada({"alertas": [{"tipo": "baja", "nivel": 80}], "vender_en": {"baja": 100, "sube": 120}}) == 100
    d = R.medir(pos(alertas=[]), 150, PROY)
    assert d["alarma"] == 75 and d["alarma_origen"] == "mesa" and "sin alarma cargada" in R.frase(d)


def test_datos_que_faltan_o_en_otra_escala():
    assert R.medir(pos(), None) is None and R.frase(None) == ""
    d = R.medir(pos(precio=10000, alertas=[]), 150, {})  # split: no compara con la compra
    assert d["ganancia_pct"] is None and d["alarma"] is None and d["objetivo"] is None
    assert R.medir({"alertas": None}, "150", None)["precio"] == 150


def velas(n=60):
    from datetime import date, timedelta
    return [{"fecha": (date(2026, 10, 20) + timedelta(days=i)).isoformat(), "apertura": 100 + i, "maximo": 103 + i, "minimo": 98 + i,
             "cierre": 101 + i} for i in range(n)]


def test_grafico_marca_operaciones_sin_duplicar():
    ops = [{"ticker": "AAA", "fecha": "2026-12-10", "cantidad": 5, "precio": 140, "compra": 100, "fecha_compra": "2026-12-01"},
           {"ticker": "AAA", "fecha": "2026-11-20", "cantidad": 7, "precio": 90, "compra": 95, "fecha_compra": "2026-11-02"},
           {"ticker": "BBB", "fecha": "2026-11-20", "cantidad": 7, "precio": 90}, None, {"ticker": "AAA", "cantidad": "x"}]
    g = grafico.armar(velas(), 150, pos(), {"piso": 75, "objetivo": 180, "opciones": [{"accion": "subir_stop", "nivel": 145}]}, PROY, ops)
    assert [(o["f"][5:], o["t"], o["q"]) for o in g["ops"]] == [("11-02", "c", 7), ("11-20", "v", 7), ("12-01", "c", 15), ("12-10", "v", 5)]
    assert g["alarma"] == 140 and g["alarma_sugerida"] == 145  # la sugerida no se muestra como cargada
    assert g["plan"]["a_objetivo_pct"] == 20.0


def test_grafico_sin_plan_sigue_igual():
    g = grafico.armar(velas(), 150)
    assert "plan" not in g and "ops" not in g and len(g["velas"]) == 60


def test_debate_lo_recibe_y_no_cambia_el_conteo():
    est = {"precios": {"AAA": {"ultimo": 150}}, "proyeccion_cartera": {"AAA": PROY}}
    e = debate_cartera.expediente("AAA", pos(), est, None)
    assert "+20,0% desde hoy" in e["plan_desde_hoy"] and "-6,7% desde hoy" in e["plan_desde_hoy"]
    assert e["fuerza_favor"] == e["fuerza_contra"] == 0
    assert "plan_desde_hoy" not in debate_cartera.expediente("AAA", None, est, None)


def test_analisis_diario_lo_informa_sin_votar(monkeypatch):
    est = {"precios": {"AAA": {"ultimo": 143}}, "proyeccion_cartera": {"AAA": PROY}}
    con = va._motivos("AAA", pos(), 143, est, {}, None)
    monkeypatch.setattr(R, "medir", lambda *a, **k: None)
    sin = va._motivos("AAA", pos(), 143, est, {}, None)
    assert con[:2] == sin[:2] and con[3] == sin[3]
    assert [x for x in con[2] if x not in sin[2]] == ["Tu plan: " + "alarma de venta $140 (-2,1% desde hoy; vendiendo ahí queda +40,0% sin comisiones), tan cerca que un día normal la puede tocar"]
    assert not any(x.startswith("Tu plan") for x in va._motivos("AAA", pos(), 139, est, {}, None, 140)[2])
