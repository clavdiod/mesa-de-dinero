"""30/12/2026: el plan de una idea del Cazador usa el plazo que el Cazador eligió (20 o 60), no siempre 20."""
from datetime import date
from types import SimpleNamespace

from mesa.agentes import riesgo
from mesa.nucleo.modelos import Senal


def _s(agente="ganadores", plazo=60, direccion=1):
    return Senal(agente, "AAA", direccion, 0.6, "x", {"plazo": plazo})


def test_usa_el_plazo_que_eligio_el_cazador():
    assert riesgo.plazo_de_idea("ganadores", [_s(plazo=60)]) == 60
    assert riesgo.plazo_de_idea("ganadores", [_s(plazo=20)]) == 20


def test_sin_plazo_valido_queda_como_antes():
    for xs in ([], [_s(plazo=None)], [_s(plazo=5)], [_s(plazo=60, direccion=-1)], [Senal("ganadores", "AAA", 1, 0.6, "x")]):
        assert riesgo.plazo_de_idea("ganadores", xs) == 20


def test_los_demas_no_cambian():
    xs = [_s(plazo=60), _s("anticipador_arg", 60), _s("profesionales", 20)]
    for a in ("anticipador_arg", "profesionales", "wallstreet", "oportunidades_mediano"):
        assert riesgo.plazo_de_idea(a, xs) == riesgo.plazo_de(a)


def test_con_60_la_alarma_y_el_objetivo_quedan_mas_lejos():
    velas = [{"maximo": 101 + i % 3, "minimo": 99 - i % 3, "cierre": 100.0} for i in range(60)]
    ctx = SimpleNamespace(titulo=lambda t: {"ultimo": 100.0}, cache=SimpleNamespace(velas=lambda t: velas), fecha=date(2026, 12, 30))
    a, b = (riesgo.armar_plan(ctx, "AAA", n) for n in (20, 60))
    assert b.stop < a.stop and b.objetivo > a.objetivo and b.vence > a.vence
