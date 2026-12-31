"""30/12: la Teoría Dabul en sombra. No mira el futuro, no se puede retocar lo anotado y la mesa solo usa el orden, para desempatar."""
import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy"); pytest.importorskip("pandas"); pytest.importorskip("sklearn")
from scripts import dabul_sombra as D


def _azar(T=700, N=4):
    r = np.random.default_rng(1); C = 20 * np.exp(np.cumsum(r.normal(0, .02, (T, N)), 0)); return {"O": C, "H": C * 1.01, "L": C * .99, "C": C, "V": r.lognormal(10, .3, (T, N))}


def test_las_pistas_no_miran_el_futuro():
    P = _azar(); spy = P["C"][:, 0]; F, G = D.pistas(P, spy), D.pistas({k: v[:500] for k, v in P.items()}, spy[:500])
    assert len(F) == 26 and all(np.allclose(F[k][:500], G[k], equal_nan=True) for k in F)


def test_marca_suba_baja_y_meseta():
    r = np.tile([.01, -.01], 200)[:, None]; quieto = np.zeros((61, 1)); arma = lambda cola: 100 * np.exp(np.cumsum(np.vstack([r, cola]), 0)); t = len(r) - 1
    ver = lambda cola: {k for k, v in D.etapas(arma(cola)).items() if v[t, 0] == 1}
    assert ver(quieto + .005) == {"suba"} and ver(quieto - .005) == {"baja"} and ver(quieto) == {"meseta"}
    assert np.isnan(D.etapas(arma(quieto))["suba"][-60:]).all()  # sin 60 ruedas por delante todavía no se sabe


def test_una_anotacion_por_semana_y_no_se_pisa(tmp_path):
    el = {"suba": ["A"], "meseta": ["B"]}
    assert D.anotar(tmp_path, "2027-01-05", el, ["A", "B"], 1) and not D.anotar(tmp_path, "2027-01-07", {"suba": ["Z"], "meseta": []}, ["Z"], 1)
    assert [json.loads(p.read_text())["suba"] for p in (tmp_path / "anotaciones").glob("*.json")] == [["A"]] and D.anotar(tmp_path, "2027-01-12", el, ["A", "B"], 1)


def test_acierto_recien_con_60_ruedas():
    cal = [f"d{i:03}" for i in range(70)]; E = {"suba": np.tile([1., 0., 0., 0.], (70, 1))}; c = {"fecha": "d005", "suba": ["A", "B"], "grupo": list("ABCD")}
    assert D.acierto(c, cal, list("ABCD"), E, "suba") == {"fecha": "d005", "elegidos_pct": 50.0, "grupo_pct": 25.0}
    assert D.acierto(c, cal[:65], list("ABCD"), E, "suba") is None


def test_la_v1_esta_congelada_y_solo_la_lee_el_desempate():
    assert len(json.loads(D.CONFIG.read_text(encoding="utf-8"))["escuela"]) == 176
    usan = [p.name for p in Path("mesa").rglob("*.py") if any(k in p.read_text(encoding="utf-8").lower() for k in ("dabul_sombra", "sombra-dabul", "dabul_v1", "t_dabul"))]
    assert sorted(usan) == ["ronda.py", "t_dabul.py"]  # solo el desempate, que informa
