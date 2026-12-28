"""27/12/2026 (Clau): perforar el mínimo de 20 ruedas no vota en acciones ni CEDEARs; en el resto y en las demás señales, todo igual."""
from datetime import date

import pytest

from mesa.agentes import analistas
from mesa.nucleo import capacitacion
from mesa.nucleo.contexto import Contexto


class Cache:
    def __init__(self, velas):
        self.v, self.indice = velas, {"X": 1}

    def velas(self, tk):
        return self.v


def _tecnico(grupo, ultimo, paso=0.0):
    vs = [{"fecha": f"d{i}", "apertura": c, "maximo": c + 1, "minimo": c - 1, "cierre": c, "volumen": 1000}
          for i in range(80) for c in [100 + paso * i + (i % 2)]]
    return analistas.tecnico(Contexto(date(2026, 12, 28), "12:00", {grupo: [{"simbolo": "X", "ultimo": ultimo}]}, cache=Cache(vs)), ["X"])


@pytest.mark.parametrize("grupo", ["acciones", "cedears"])
def test_informa_y_no_vota(grupo):
    s, = _tecnico(grupo, 90)
    assert (s.direccion, s.fuerza, s.evaluable, s.veto) == (0, 0.0, False, False)
    assert "Perfora el mínimo de 20 ruedas" in s.texto and "Solo información" in s.texto


def test_los_bonos_siguen_igual():
    s, = _tecnico("soberanos", 90)
    assert (s.direccion, s.fuerza, s.evaluable) == (-1, 0.7, True)


@pytest.mark.parametrize("grupo", ["acciones", "cedears"])
def test_el_quiebre_del_maximo_sigue_votando(grupo):
    s, = _tecnico(grupo, 200, paso=0.5)
    assert (s.direccion, s.fuerza, s.evaluable) == (1, 0.7, True)


def test_la_capacitacion_no_cuenta_la_perforacion():
    vs = [{"cierre": c, "maximo": c + .1, "minimo": c - .1} for i in range(120) for c in [200 - i]]
    assert capacitacion._senales_tecnico(vs, {"rsi_bajo": 0, "rsi_alto": 101, "ventana_quiebre": 20}) == []
