"""Ranking argentino en sombra (1/1/2027): anota sin pisar, mide sin mirar el futuro y la mesa no lo usa."""
import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy"); pd = pytest.importorskip("pandas"); pytest.importorskip("sklearn")
from scripts import ranking_arg as RA
from scripts import ranking_arg_sombra as S


def mercado(T=800, n=32, semilla=1):
    R = np.random.default_rng(semilla); fe = [str(x)[:10] for x in pd.bdate_range("2023-09-01", periods=T)]; tk = list(RA.SECT)[:n]
    c = 100 * np.exp(R.normal(0, .02, (T, n)).cumsum(0)); f = lambda x: pd.DataFrame(x, fe, tk)
    return {"o": f(c), "c": f(c), "h": f(c * 1.01), "l": f(c * .99), "v": f(np.exp(R.normal(0, .4, (T, n)) + 12))}


def test_las_pistas_y_los_puntajes_no_cambian_si_cambia_el_futuro():
    P = mercado(); corto = {k: x.iloc[:-40] for k, x in P.items()}; largo = RA.preparar(P, 30); D = RA.preparar(corto, 30)
    a, b = ({**RA.pistas(d), **RA.nuevas(d, {})} for d in (D, largo)); dia = D["c"].index[-1]
    for k in a:
        if k != "mismo mes otros anios": assert np.allclose(a[k].loc[dia], b[k].loc[dia], equal_nan=True), k
    assert S.puntaje_modelo(D, {k: x for k, x in a.items() if k != "mismo mes otros anios"}, 100)[0].keys() == {t for t in D["ok"] if D["ok"][t].iloc[-1]}


def test_anota_una_vez_y_no_pisa(tmp_path):
    x = {"modelo": S.puntas({f"T{i}": i for i in range(30)}), "regla": S.puntas({f"T{i}": -i for i in range(30)}), "grupo": ["T1"]}
    assert x["modelo"]["mejores"] == ["T29", "T28", "T27", "T26", "T25"] and x["modelo"]["peores"] == ["T0", "T1", "T2", "T3", "T4"]
    assert S.anotar(tmp_path, "2027-01-04", x) and not S.anotar(tmp_path, "2027-01-04", {**x, "grupo": []})
    assert json.loads((tmp_path / "anotaciones/2027-01-04.json").read_text())["grupo"] == ["T1"]


def test_mide_desde_el_cierre_siguiente_y_solo_si_termino(tmp_path):
    P = mercado(); tk = list(P["c"].columns); i = 760
    for k in "oc": P[k].iloc[i + 2:, :5] *= 1.10; P[k].iloc[i + 1, 5:10] *= 1.0
    D = RA.preparar(P, 30); g = tk; c = {"fecha": D["c"].index[i], "version": S.VERSION, "modelo": {"mejores": tk[:5], "peores": tk[5:10]}, "regla": {"mejores": tk[5:10], "peores": tk[:5]}, "grupo": g}
    r = lambda t: (D["c"][t].iloc[i + 21] / D["c"][t].iloc[i + 1] - 1) * 100
    m = S.medir(c, D); assert m["modelo"]["diferencia"] == pytest.approx(np.mean([r(t) for t in tk[:5]]) - np.mean([r(t) for t in tk[5:10]]), abs=.02) == pytest.approx(-m["regla"]["diferencia"], abs=.02)
    assert S.medir({**c, "fecha": D["c"].index[-21]}, D) is None and S.medir({**c, "fecha": D["c"].index[-22]}, D)
    S.anotar(tmp_path, c["fecha"], {k: c[k] for k in ("modelo", "regla", "grupo")}); x = S.informe(tmp_path, D); assert x["veredicto"]["modelo"]["estado"] == "PRONTO" and "No son recomendaciones" in (tmp_path / "INFORME.md").read_text()


def test_veredicto():
    R = np.random.default_rng(0); v = lambda m, n: S.veredicto(list(R.normal(m, 1, n)))["estado"]
    assert v(3, 239) == "PRONTO" and v(3, 240) == "CONFIRMA" and v(-1, 300) == "NO FUNCIONA" and S.veredicto([])["promedio"] is None
    assert S.veredicto([x for k in range(12) for x in [(-5, 6)[k % 2]] * 20])["estado"] == "SIGUE"


def test_la_mesa_no_lo_usa_y_el_flujo_no_tiene_secretos():
    assert not [p for p in Path("mesa").rglob("*.py") if "ranking_arg" in p.read_text(encoding="utf-8")]
    w = Path(".github/workflows/ranking-arg.yml").read_text(encoding="utf-8"); assert "secrets." not in w and "HEAD:sombra-ranking-arg" in w and "push:" not in w.split("jobs:")[0]
