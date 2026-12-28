"""27/12/2026 (Clau: "que ninguna enseñanza se oponga a otra"): tope por tema con lo que de verdad tenés y alarma tocada a la vista."""
from datetime import date
from types import SimpleNamespace as NS

import pytest

from mesa import ronda
from mesa.agentes import riesgo
from mesa.agentes import veredicto_alarma as V

HOY = date(2026, 12, 28)


def _p(tk, decision, fecha="2026-12-20"):
    return {"ticker": tk, "decision": decision, "fecha": fecha}


def test_lo_rechazado_vencido_o_viejo_no_cuenta():
    ps = [_p("NVDA", "rechazada"), _p("AMD", "vencida"), _p("TSM", "aprobada", "2026-11-30"), _p("MU", "aprobada"), _p("ASML", "pendiente")]
    assert riesgo.tomados(ps, [{"ticker": "avgo"}], HOY) == ["AVGO", "MU", "ASML"]


def test_quince_cedears_de_temas_distintos_no_frenan():
    e = {"tomados": ["KO", "MELI", "DIS", "WMT", "NVDA", "IBIT", "GLD"]}
    assert riesgo.mismo_tema("AAPL", e) == (None, []) and riesgo.mismo_tema("AMD", e) == ("chips_ia", ["NVDA"])


def test_el_tope_sigue_valiendo_por_tema_y_no_cuenta_dos_veces_la_linea_en_dolares():
    assert len(riesgo.mismo_tema("AMD", {"tomados": ["NVDA", "NVDAD", "TSM"]})[1]) == 2
    assert riesgo.mismo_tema("NVDA", {"tomados": ["NVDA", "NVDAD"]}) == ("chips_ia", [])
    assert riesgo.mismo_tema("GGAL", {"tomados": ["BMA", "SUPV"]}) == ("bancos", ["BMA", "SUPV"])


class A(dict):
    def put(self, k, v):
        self[k] = v


def _tarjeta(monkeypatch, precio, extra=None, con=(), hora="12:00", alm=None):
    monkeypatch.setattr(V, "extras_de", lambda *a: {})
    monkeypatch.setattr(V, "armar_debate", lambda *a, **k: None)
    c = {"ticker": "XX", "precio": 100, "cantidad": 10, "alertas": [{"id": "1", "tipo": "baja", "nivel": 92}], **(extra or {})}
    seg = {"XX": {"ticker": "XX", "sugerida": "vender_todo", "titular": "VENDER", "color": "rojo", "por_que": "", "opciones": [], "precio": precio, "piso": 92.0}}
    ctx = NS(hora=hora, titulo=lambda t: {"ultimo": precio, "grupo": "cedears", "variacion": -1.0})
    est = {"opinion_cartera": {"XX": {"a_favor": [], "en_contra": list(con)}}, "precios": {}, "senales": []}
    av = ronda._veredictos_cartera(ctx, A() if alm is None else alm, [c], HOY, seg, [{"ticker": "XX (VENDER)", "texto": "x"}], est, None, False)
    return seg["XX"], av


@pytest.mark.parametrize("con", [(), ("Fuerza relativa",)])
def test_con_la_alarma_tocada_no_queda_en_verde(monkeypatch, con):
    g, av = _tarjeta(monkeypatch, 91.0, con=con)
    assert g["color"] == "amar" and g["titular"].startswith("TOCÓ TU ALARMA (92,00)") and g["sugerida"] == "mantener" and "alarma de venta (92,00)" in g["por_que"]
    (a,), otros = av
    assert otros == [] and a["ticker"] == "XX (tocó tu alarma)" and "La mesa no confirma vender" in a["texto"] and "ahora 91,00" in a["texto"]


def test_sin_tocar_o_si_decidiste_mantener_sigue_igual(monkeypatch):
    assert _tarjeta(monkeypatch, 95.0)[0]["titular"].startswith("MANTENER")
    for x in ({"largo_plazo": True}, {"mantener_decidido": "2026-12-20"}, {"hasta_recuperar": True}):
        assert "alarma_tocada" not in _tarjeta(monkeypatch, 91.0, x)[0]
    assert "alarma_tocada" not in _tarjeta(monkeypatch, 91.0, hora="10:40")[0]


def test_argentina_que_cae_se_vota_y_la_que_perforo_el_minimo_no():
    from mesa.agentes import comite
    s = [{"agente": a, "direccion": 1, "fuerza": 0.8, "texto": ""} for a in ("anticipador_arg", "wallstreet")]
    v = lambda est: comite.votar({"ticker": "X", "grupo": "acciones", "senales": s, "estructura": est}, {})
    assert v({"estado": "cayendo"})["aprobada"] and v(None)["aprobada"]
    x = v({"estado": "cayendo", "minimo_anual": "perforado"})
    assert not x["aprobada"] and "mínimo anual" in x["motivo"]


def test_sin_alarma_cargada_dice_que_es_el_piso_de_la_mesa(monkeypatch):
    assert _tarjeta(monkeypatch, 91.0, {"alertas": []})[0]["titular"].startswith("TOCÓ EL PISO DE LA MESA (92,00)")


def test_avisa_una_vez_por_nivel_y_vuelve_si_movés_la_alarma(monkeypatch):
    alm = A()
    n = lambda **k: len(_tarjeta(monkeypatch, 91.0, alm=alm, **k)[1][0])
    assert [n(), n(), n(hora="12:10")] == [1, 0, 0]
    assert n(extra={"alertas": [{"id": "2", "tipo": "baja", "nivel": 93}]}) == 1


def test_no_avisa_sin_tocar_sin_alarma_cargada_ni_si_decidiste_mantener(monkeypatch):
    for p, x, h in ((95.0, None, "12:00"), (91.0, {"alertas": []}, "12:00"), (91.0, {"largo_plazo": True}, "12:00"), (91.0, {"mantener_decidido": "2026-12-20"}, "12:00"), (91.0, None, "10:40")):
        assert _tarjeta(monkeypatch, p, x, hora=h)[1][0] == []


def test_la_notificacion_no_tapa_la_alarma_con_una_propuesta():
    ctx = NS(hora="12:00", por_simbolo={}, extra={}, riesgo_pais={}, riesgo_pais_ayer=None)
    a = {"ticker": "XX (tocó tu alarma)", "texto": "🔔 Tocó tu alarma de venta (92,00): ahora 91,00."}
    solo = ronda._parte_ronda(ctx, HOY, [], [a], [a], [], [], [], 3, [{"ticker": "XX"}])
    assert solo["nivel"] == "atencion" and "Tocó tu alarma" in solo["texto"]
    assert "Tocó tu alarma" in ronda._parte_ronda(ctx, HOY, [{"ticker": "KO"}], [a], [a], [], [], [], 3, [{"ticker": "XX"}])["texto"]
