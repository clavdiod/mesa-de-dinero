import importlib.util
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np

_s = importlib.util.spec_from_file_location("crt", Path(__file__).resolve().parents[1] / "scripts" / "probar_crt.py")
crt = importlib.util.module_from_spec(_s); _s.loader.exec_module(crt)
A = lambda *x: np.array(x, float)


def test_salidas():
    f = lambda o, h, l, c: crt.salida(A(*o), A(*h), A(*l), A(*c), 0, 95, 110, 2)
    assert f([100, 100], [101, 111], [99, 99], [100, 110])[2] == "objetivo"
    assert f([100, 100], [111, 100], [94, 99], [100, 100])[2] == "stop"            # tocó los dos el mismo día: cuenta stop
    r = f([100, 90], [101, 91], [99, 89], [100, 90])
    assert r[2] == "stop" and abs(r[0] - (-0.10 - crt.COM)) < 1e-9                 # abrió debajo del stop: sale a la apertura
    assert f([100, 100], [101, 101], [99, 99], [100, 102])[2] == "tiempo"


def test_en_un_paseo_al_azar_no_inventa_ventaja():
    g = np.random.default_rng(3); S = {}
    for k in range(40):
        p = 100 * np.exp(np.cumsum(g.normal(0, .004, (2000, 8)).ravel())).reshape(2000, 8)
        S[k] = [{"fecha": (date(2015, 1, 1) + timedelta(days=i)).isoformat(), "o": x[0], "h": x.max(), "l": x.min(), "c": x[-1]} for i, x in enumerate(p)]
    xs = [x for f in S.values() for x in crt.casos(f, "diaria", 1.0, random.Random(1))]
    assert len(xs) > 500 and abs(np.mean([x["r"] - x["az"] for x in xs])) < 0.003
