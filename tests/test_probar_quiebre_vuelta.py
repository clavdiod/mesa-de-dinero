import os, sys

import numpy as np
import pytest

pytest.importorskip("pandas")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import probar_quiebre_vuelta as Q


def _panel(c):
    c = np.array(c, float)[:, None]
    return {"O": c, "H": c + .5, "L": c - .5, "C": c, "V": np.ones_like(c)}


SUBE = list(np.linspace(80, 100, 25)); BAJA = list(np.linspace(99, 92, 12)) + [95, 98]  # resistencia = 100,5


def test_secuencia_completa():
    c = SUBE + BAJA + [103, 104, 101, 101.2, 103]
    q, s, niv, dq = Q.secuencia(_panel(c)); i = len(SUBE + BAJA)
    assert list(np.flatnonzero(q[:, 0])) == [i] and list(np.flatnonzero(s[:, 0])) == [i + 4]
    assert niv[i + 4, 0] == 100.5 and dq[i + 4, 0] == i


def test_cierre_debajo_anula():
    assert not Q.secuencia(_panel(SUBE + BAJA + [103, 104, 101, 99, 103, 105]))[1].any()


def test_sin_vuelta_no_hay_senal():
    assert not Q.secuencia(_panel(SUBE + BAJA + list(range(103, 125, 2))))[1].any()


def test_no_mira_el_futuro_y_espejo():
    R = np.random.default_rng(1); C = 100 * np.exp(np.cumsum(R.normal(0, .02, (900, 30)), 0)); O = C * np.exp(R.normal(0, .005, C.shape))
    P = {"O": O, "C": C, "H": np.maximum(O, C) * 1.005, "L": np.minimum(O, C) * .995, "V": np.ones_like(C)}
    S, niv, _ = Q.senales(P); assert S["vuelta"].sum() > 50 and S["vuelta_abajo"].sum() > 50
    for t in (300, 555, 780):
        S2, n2, _ = Q.senales({k: v[:t] for k, v in P.items()})
        for k in S: assert (S[k][:t] == S2[k]).all(), k
        assert np.array_equal(niv[:t], n2, equal_nan=True)
    d, j = np.nonzero(S["vuelta"]); assert (C[d, j] > niv[d, j]).all()
    Z = np.full((900, 30), 0.0); Z[:-20] = C[20:] / C[:-20] - 1; R2 = np.random.default_rng(2)
    o = Q.con_salida(S["vuelta"], P, Z, np.arange(900) // 60, R2, lambda t, a, b: C[t, b] < niv[a, b], 60) if Q.PP.OPC.update(entrada="O") is None else 0
    assert not o["pasa"]
