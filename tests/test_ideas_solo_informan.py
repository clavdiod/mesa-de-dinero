"""26/12/2026 (Clau): rebote en soporte, quiebre con volumen y retroceso a la media no pagan la comisión con la historia: solo informan."""
import pytest

from mesa.agentes import comite, oportunidades as op
from mesa.nucleo.modelos import Senal

TRES = list(op.SOLO_INFORMAN)


def _o(setup, tk="GGAL"):
    return {"ticker": tk, "setup": setup, "motivo": "m", "semaforo": "verde", "puntaje": 1.5}


def _filtrar(setup):
    por = {"GGAL": [Senal("wallstreet", "GGAL", 1, 0.9, "x"), Senal("anticipador_arg", "GGAL", 1, 0.9, "x")]}
    return op.filtrar_por_mesa({"corto": [_o(setup)], "mediano": []}, por, set(), lambda *a: 1.0)["corto"][0]["mesa"]


@pytest.mark.parametrize("setup", TRES)
def test_no_votan_pero_se_ven(setup):
    s, = op.como_senales({"mediano": [_o(setup)]})
    assert s.direccion == 0 and s.fuerza == 0 and not s.evaluable and "solo información" in s.texto


@pytest.mark.parametrize("setup", TRES)
def test_no_salen_aprobadas_aunque_otros_confirmen(setup):
    m = _filtrar(setup)
    assert not m["aprobada"] and "no paga la comisión" in m["motivo"] and m["a_favor"] == ["anticipador_arg", "wallstreet"]


@pytest.mark.parametrize("setup", ["CEDEAR barato por dólar implícito", "La historia acompaña"])
def test_las_otras_siguen_igual(setup):
    s, = op.como_senales({"corto": [_o(setup)]})
    assert s.direccion == 1 and s.fuerza == 0.75 and s.evaluable
    assert _filtrar(setup)["aprobada"]


def test_no_suman_en_el_comite():
    otra = {"agente": "wallstreet", "ticker": "GGAL", "direccion": 1, "fuerza": 0.9, "texto": ""}
    s = op.como_senales({"mediano": [_o(TRES[2])]})[0].dict()
    v = comite.votar({"ticker": "GGAL", "senales": [otra, s]}, {})
    assert v["n_favor"] == 1 and not v["aprobada"]


def test_los_nombres_son_los_que_usa_detectar():
    import inspect
    fuente = inspect.getsource(op.detectar)
    assert all(f'"{s}"' in fuente for s in TRES)
