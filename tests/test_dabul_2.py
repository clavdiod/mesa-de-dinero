"""01/01/2027: Dabul 2 no mira el futuro, encuentra lo que dice medir y, si falla, el desempate sigue con la v1. Datos inventados."""
import json

import pytest

np = pytest.importorskip("numpy"); pytest.importorskip("pandas"); pytest.importorskip("sklearn")
from scripts import dabul_2 as D, dabul_sombra as V1


def _panel(T=1300, N=30, semilla=1):
    r = np.random.default_rng(semilla); m = r.normal(0, .01, (T, 1)); C = 20 * np.exp(np.cumsum(m * r.uniform(.5, 1.5, N) + r.normal(0, .015, (T, N)), 0)); return {"O": C, "H": C * 1.01, "L": C * .99, "C": C, "V": r.lognormal(10, .3, (T, N))}


def test_las_pistas_nuevas_no_miran_el_futuro():
    P = _panel(); F, G = D.extras(P), D.extras({k: v[:1100] for k, v in P.items()}); assert len(F) == 8 and all(np.allclose(F[k][:1100], G[k], equal_nan=True) for k in F)


def test_el_resorte_descuenta_al_mercado():
    P = _panel(); C = P["C"].copy(); t = np.arange(1280, 1300); C[t] *= np.exp(-.01 * np.arange(1, 21))[:, None]; C[t, 0] *= np.exp(-.02 * np.arange(1, 21))  # cae todo el mercado; el papel 0, bastante más
    x = D.extras({**P, "C": C})["resorte de 20"][-1]; assert np.argmax(x) == 0


def test_juntar_promedia_puestos_y_pide_los_dos():
    z = D.juntar([.3, .2, .1, .9], [1., 3., 2., np.nan]); assert list(np.argsort(-z[:3])) == [1, 0, 2] and np.isnan(z[3])


def test_si_dabul_2_falla_queda_la_v1(tmp_path, monkeypatch):
    cal = ["2026-12-30", "2026-12-31"]; tks = [f"T{i}" for i in range(120)]; P = {k: np.ones((2, 120)) for k in "OHLCV"}
    from datetime import datetime
    monkeypatch.setattr(V1, "ahora", lambda: datetime(2027, 1, 2)); monkeypatch.setattr(V1.S, "datos", lambda *a: ({}, cal)); monkeypatch.setattr(V1.S, "panel", lambda *a: (P, tks)); monkeypatch.setattr(V1.gratis, "yahoo_ohlcv", lambda *a: [{"fecha": f, "c": 1.0} for f in cal])
    monkeypatch.setattr(V1, "elegir", lambda *a: ({"suba": tks[:12], "meseta": tks[:12]}, tks, 1, {t: 1 - i / 200 for i, t in enumerate(tks)}))
    def roto(*a): raise RuntimeError("x")
    monkeypatch.setattr(V1.D2, "orden", roto); V1.main(tmp_path, True); x = json.loads((tmp_path / "puestos.json").read_text()); assert x["orden"] == tks and "orden_2" not in x
    monkeypatch.setattr(V1.D2, "orden", lambda *a: tks[::-1]); V1.main(tmp_path, True); x = json.loads((tmp_path / "puestos.json").read_text()); assert x["orden"] == tks and x["orden_2"] == tks[::-1]
