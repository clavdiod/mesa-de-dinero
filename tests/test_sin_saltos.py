"""29/12: las divisiones de acciones mal cargadas no entran en lo que aprende el Anticipador ARG."""
from mesa.agentes import anticipadores as A


def _v(*cs):
    return [{"fecha": f"2026-01-{i + 1:02d}", "c": c, "h": c, "l": c, "o": c, "v": 1} for i, c in enumerate(cs)]


def test_corta_despues_del_ultimo_salto():
    assert [x["c"] for x in A.sin_saltos(_v(10, 11, 110, 112, 11, 12))] == [11, 12]


def test_no_toca_movimientos_reales():
    v = _v(100, 45, 50, 120, 121)  # la caída de agosto de 2019 y un rebote grande quedan
    assert A.sin_saltos(v) is v


def test_vacio():
    assert A.sin_saltos([]) == []


def test_datos_arg_limpia(monkeypatch):
    from mesa.datos import gratis
    fs = [f"{2020 + i // 336}-{i // 28 % 12 + 1:02d}-{i % 28 + 1:02d}" for i in range(700)]
    v = [{"fecha": f, "c": 1000.0 if i < 200 else 10.0, "h": 10.0, "l": 10.0, "o": 10.0, "v": 1} for i, f in enumerate(fs)]
    monkeypatch.setattr(gratis, "yahoo_ohlcv", lambda s, r: v)
    monkeypatch.setattr(gratis, "series_macro", lambda a: {"riesgo_pais": {}, "ccl": {f: 1.0 for f in fs}})
    monkeypatch.setattr(A, "merval_pesos", lambda r, a: {})
    acc = A.datos_arg(["X"])[0]
    assert len(acc["X"]) == 500 and {x["c"] for x in acc["X"]} == {10.0}
