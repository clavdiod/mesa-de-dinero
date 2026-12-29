"""Cuentas de scripts/probar_kelly.py con datos inventados (sin red)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import probar_kelly as K


def test_kelly_formula():
    # 60% de aciertos, gana 10%, pierde 10%: f = 0,6/0,1 - 0,4/0,1 = 2
    assert abs(K.kelly(np.array([.1] * 6 + [-.1] * 4)) - 2) < 1e-9
    assert K.kelly(np.array([.1] * 4 + [-.1] * 6)) == 0      # sin ventaja, no compra


def test_salida():
    P = {k: np.full((30, 1), 100.0) for k in "OHLC"}
    assert K.salida(P, 5, 0, 10, .1, "O") == (100, 100, 15)
    P["O"][9] = P["L"][9] = 80                               # abre debajo de la alarma: sale a la apertura
    assert K.salida(P, 5, 0, 10, .1, "O") == (100, 80, 9)


def mundo(deriva_a, deriva_b, T=900, N=40):
    R = np.random.default_rng(1); S = R.random((T, N)) < .02; r = R.normal(0, .01, (T, N))
    A = S.copy(); A[:, N // 2:] = False; B = S.copy(); B[:, :N // 2] = False
    for M, m in ((A, deriva_a), (B, deriva_b)):
        for i, j in zip(*np.nonzero(M)): r[i + 1:i + 21, j] += m
    C = 100 * np.exp(np.cumsum(r, 0)); O = np.vstack([C[:1], C[:-1]]); P = {"O": O, "C": C, "H": np.maximum(O, C) * 1.003, "L": np.minimum(O, C) * .997, "V": np.ones((T, N)) * 1e6}
    f = [str(np.datetime64("2018-01-01") + k) for k in range(T)]
    return K.Mundo("X", P, f, {"buena": (A, 20, 0), "mala": (B, 20, 0)}, "O", 0.0, 260)


def test_sin_futuro():
    """El f de un día no cambia si se cambia lo que pasa después."""
    m = mundo(.004, -.004); assert m.K[0, -1] > 1 and m.K[1, -1] == 0
    t = 600; P2 = {k: v.copy() for k, v in m.P.items()}
    for k in "OHLC": P2[k][t + 1:] *= np.linspace(1, 3, len(P2[k]) - t - 1)[:, None]
    n = K.Mundo("X", P2, m.fe, {"buena": (np.isin(np.arange(900), []) [:, None] | S(m, 0), 20, 0), "mala": (S(m, 1), 20, 0)}, "O", 0.0, 260)
    assert np.array_equal(m.K[:, :t + 1], n.K[:, :t + 1], equal_nan=True)


def S(m, r):
    x = np.zeros(m.P["C"].shape, bool)
    for t, js in enumerate(m.dia[r]): x[t, js] = True
    return x


def test_cartera_cuadra_y_kelly_elige():
    m = mundo(.004, -.004); K.SORTEOS = 3
    h = m.cartera("hoy", 1, 1); k = m.cartera("kelly", .25, 1)
    assert (h[1] <= 1 + 1e-9).all() and (k[1] <= 1 + 1e-9).all()   # nunca con deuda
    assert k[0][-1] > h[0][-1]                                     # con una regla buena y una mala, tiene que ganar
    K.examen(m)
