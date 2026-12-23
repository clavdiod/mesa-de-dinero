"""El motor de scripts/probar_tamano.py contra cuentas hechas a mano."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

_e = importlib.util.spec_from_file_location("probar_tamano", Path(__file__).parents[1] / "scripts/probar_tamano.py")
pt = importlib.util.module_from_spec(_e)
_e.loader.exec_module(pt)

S, Q, W = np.array([0]), np.array([[0, 1]]), np.array([[.5, .5]])


def _p(a, b=None):
    x = np.array([a, b or [100] * len(a)], float).T
    return x, x.copy()


def test_sin_regla_y_comision():
    C, O = _p([100, 100, 200])
    assert pt.simular(C, O, S, Q, W, 2, com=0)[0][0] == pytest.approx(.5)
    assert pt.simular(C, O, S, Q, W, 2, com=.01)[0][0] == pytest.approx(1.5 * .99 ** 2 - 1)


def test_recorta_en_la_apertura_siguiente():
    # cierre 2: 100+50 -> peso 2/3; recorta a 60%, vende 10% (15 de 150) en la apertura 3, a 200
    C, O = _p([100, 100, 200, 100, 100])
    O[3, 0] = 200
    r, _, n = pt.simular(C, O, S, Q, W, 3, cap=.6, com=0)
    # quedan 0,9/200 papeles = 0,45 a precio 100, más 0,5 y 0,10 en caja
    assert r[0] == pytest.approx(.45 + .5 + .10 - 1) and n[0] == 1
    r2 = pt.simular(C, O, S, Q, W, 3, cap=.6, canasta=np.array([1, 1, 1, 1, 1.]), com=0)[0][0]
    assert r2 == pytest.approx(.45 + .5 + .10 - 1)
    r3 = pt.simular(C, O, S, Q, W, 4, cap=.6, canasta=np.array([1, 1, 1, 1, 2.]), com=0)[0][0]
    assert r3 == pytest.approx(.45 + .5 + .20 - 1)


def test_doble_limite_vende_por_alarma_y_no_recorta_antes():
    C, O = _p([100, 100, 200, 170, 150, 50])
    r, _, n = pt.simular(C, O, S, Q, W, 5, cap=.6, alto=.9, trail=.10, com=0)
    assert n[0] == 1 and r[0] == pytest.approx(.5 * 1.5 + .5 - 1)   # cierre 170 < 180: vende en la apertura a 150


def test_caida_y_sin_mirar_el_futuro():
    C, O = _p([100, 100, 200, 100])
    assert pt.simular(C, O, S, Q, W, 3, com=0)[1][0] == pytest.approx(1 / 1.5 - 1)
    a = pt.simular(C, O, S, Q, W, 2, cap=.6, com=0)[0][0]
    C[3] = O[3] = 1
    assert pt.simular(C, O, S, Q, W, 2, cap=.6, com=0)[0][0] == a
