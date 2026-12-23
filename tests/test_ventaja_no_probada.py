"""23/12: lo que el test de permutación no pudo probar propone con la mitad del monto; el Anticipador de CEDEARs solo confirma."""
from datetime import date
from types import SimpleNamespace

import pytest

from mesa.agentes import comite, posiciones as po

HOY = date(2026, 12, 21)


@pytest.mark.parametrize("tipo", ["rebote", "retroceso", "panico"])
def test_acciones_a_la_mitad_con_aviso(tipo):
    n, txt = po.mitad_no_probada(tipo, "acciones", 101)
    assert n == 50 and "Ventaja no probada" in txt and "a la mitad" in txt


def test_cedears_no_cambian():
    assert po.mitad_no_probada("panico", "cedears", 100) == (100, "")


def test_bordes():
    assert po.mitad_no_probada("rebote", "acciones", 1)[0] == 1 and "mínima" in po.mitad_no_probada("rebote", "acciones", 1)[1]
    assert po.mitad_no_probada("rebote", "acciones", None)[0] is None and po.mitad_no_probada("rebote", "acciones", 0)[0] == 0


class Al(dict):
    def put(self, k, v): self[k] = v
    def get(self, k, d=None): return dict.get(self, k, d)


def _propuesta(monkeypatch, max_monto=None):
    velas = [{"fecha": f"{2024 + i // 336}-{1 + i % 336 // 28:02d}-{1 + i % 28:02d}", "cierre": 1000 + (i % 7), "maximo": 1010, "minimo": 990, "apertura": 1000,
              "volumen": 1000} for i in range(300)]
    t = {"ultimo": 1000.0, "venta": 1001.0, "compra": 999.0, "grupo": "acciones", "monto": 1e9, "variacion": 0.1}
    monkeypatch.setattr(po, "frenos_mesa", lambda *a: [])  # velas inventadas: la ficha en frío las frena con razón
    ctx = SimpleNamespace(titulo=lambda k: t, cache=SimpleNamespace(velas=lambda k: velas), por_simbolo={"PAMP": t}, fecha=HOY, hora="12:00",
                          riesgo_pais={"valor": 500}, extra={})
    a = Al({po.CLAVE_CAND: {"fecha": HOY.isoformat(), "hora": "12:00", "lista": [{"ticker": "PAMP", "tipo": "retroceso", "rsi": 28, "sobre200": 5.0}]}})
    return po.proponer(ctx, a, HOY, [], [], 100_000, "12:05", max_monto)


def test_la_propuesta_completa_sale_a_la_mitad(monkeypatch):
    con = _propuesta(monkeypatch); con_tope = _propuesta(monkeypatch, 50_000)
    monkeypatch.setattr(po, "mitad_no_probada", lambda tipo, grupo, cant: (cant, ""))
    sin = _propuesta(monkeypatch); sin_tope = _propuesta(monkeypatch, 50_000)
    assert len(con) == len(sin) == 1
    assert con[0]["cantidad_sugerida"] == sin[0]["cantidad_sugerida"] // 2 > 0
    assert con_tope[0]["cantidad_sugerida"] == sin_tope[0]["cantidad_sugerida"] // 2 > 0
    assert con[0]["monto_sugerido"] == round(con[0]["cantidad_sugerida"] * con[0]["plan"]["entrada"])
    assert "Ventaja no probada" in con[0]["resumen_jefe"] and any("Ventaja no probada" in x for x in con[0]["riesgo"]["avisos"])
    assert con[0]["ventaja_no_probada"] and "ventaja_no_probada" not in sin[0]
    assert con[0]["plan"] == sin[0]["plan"]  # alarma, objetivo y plazo no cambian


def _c(*ss):
    return {"ticker": "NVDA", "grupo": "cedears", "senales": [{"agente": a, "direccion": 1, "fuerza": f, "texto": ""} for a, f in ss]}


def test_anticipador_solo_confirma():
    solo = comite.votar(_c(("anticipador", 0.8), ("oportunidades_mediano", 0.8), ("economista", 0.8)), {"anticipador": {"peso": 2.0}})
    assert not solo["aprobada"] and "probado con la historia" in solo["motivo"]
    con_gap = comite.votar(_c(("anticipador", 0.8), ("ganadores", 0.8)), {"anticipador": {"peso": 2.0}})
    assert con_gap["aprobada"]  # sigue sumando como segundo analista
    assert next(v for v in con_gap["votos"] if v["agente"] == "anticipador")["peso"] == 0.7
    assert "anticipador" not in comite.PROPONEN and "anticipador_arg" in comite.PROPONEN & comite.HISTORIA
