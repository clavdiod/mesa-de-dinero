"""Ganadoras de 6 años en sombra (2/1/2027): anota sin pisar, no mira el futuro, mide desde el cierre siguiente y la mesa no lo usa."""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from scripts import ganadoras_sombra as S

DIAS = [d.isoformat() for k in range(2900) if (d := date(2019, 1, 1) + timedelta(k)).weekday() < 5]
mercado = lambda n=14, desde=0: {f"T{i:02d}": [(f, (1 + i * 1e-4) ** k) for k, f in enumerate(DIAS[desde:])] for i in range(n)}


def test_elige_las_que_mas_ganaron_sin_mirar_el_futuro():
    M = mercado(); f = DIAS[1700]; a = S.elegir(M, f); assert a["elegidas"] == [f"T{i:02d}" for i in range(13, 3, -1)] and len(a["grupo"]) == 14
    M["T00"] = [(d, v * (100 if d > f else 1)) for d, v in M["T00"]]; assert S.elegir(M, f) == a
    M["NUEVA"] = [(d, 9.0 ** k) for k, d in enumerate(DIAS[1500:1800])]; M["VIEJA"] = [(d, 1.01 ** k) for k, d in enumerate(DIAS[:1600])]; assert S.elegir(M, f) == a


def test_una_division_mal_cargada_no_es_ganancia_y_hoy_no_entra():
    v = [{"fecha": d, "c": c} for d, c in (("2027-01-04", 100), ("2027-01-05", 10), ("2027-01-06", 11), ("2027-01-07", 50))]
    assert S.serie(v, "2027-01-07") == [("2027-01-04", 1.0), ("2027-01-05", 1.0), ("2027-01-06", pytest.approx(1.1))]


def test_una_por_mes_y_no_pisa(tmp_path):
    assert S.anotar(tmp_path, "2027-01-04", {"elegidas": ["A"], "grupo": ["A"]}) and not S.anotar(tmp_path, "2027-01-29", {"elegidas": ["B"], "grupo": ["B"]}) and S.anotar(tmp_path, "2027-02-01", {"elegidas": ["B"], "grupo": ["B"]})
    assert json.loads((tmp_path / "anotaciones/2027-01.json").read_text())["elegidas"] == ["A"]


def test_mide_desde_el_cierre_siguiente(tmp_path):
    i = 1700; M = {f"T{k:02d}": [(d, (2.0 if j > i else 1.0) * (1.5 if k < 10 and j > i + 5 else 1)) for j, d in enumerate(DIAS)] for k in range(20)}; c = {"fecha": DIAS[i], "elegidas": [f"T{k:02d}" for k in range(10)], "grupo": sorted(M)}
    m = S.medir(c, M, DIAS); assert m["63"]["elegidas"]["gana"] == pytest.approx(48.2) and m["63"]["grupo"]["gana"] == pytest.approx(23.5) and m["252"]["diferencia"] == pytest.approx(24.7)
    m = S.medir(c, M, DIAS[:i + 64]); assert "63" not in m and m["hasta_hoy"]["ruedas"] == 62 and "hasta_hoy" not in S.medir(c, M, DIAS[:i + 2])
    M["T00"] = M["T00"][:i + 20]; assert S.medir(c, M, DIAS)["252"]["elegidas"]["dejaron_de_cotizar"] == 1
    S.anotar(tmp_path, c["fecha"], {**{k: c[k] for k in ("elegidas", "grupo")}, "ganaron_por_anio_pct": {}}); assert S.informe(tmp_path, M, DIAS)["veredicto"]["estado"] == "PRONTO" and "No son recomendaciones" in (tmp_path / "INFORME.md").read_text()


def test_peor_caida():
    s = {"A": list(zip(DIAS[:4], (1.0, 2.0, 1.0, 1.5)))}; assert S.canasta(s, ["A"], DIAS[:4])["cae"] == -50.0


def test_veredicto():
    v = lambda a, b, n=120: S.veredicto([x for k in range(n // 12) for x in [(a, b)[k % 2]] * 12])["estado"]
    assert v(5, 6, 108) == "PRONTO" and v(5, 6) == "CONFIRMA" and v(-5, 1) == "NO FUNCIONA" and v(-15, 20) == "SIGUE" and S.veredicto([])["promedio"] is None


def test_la_mesa_no_lo_usa_y_el_flujo_no_tiene_secretos():
    assert not [p for p in Path("mesa").rglob("*.py") if "ganadoras_sombra" in p.read_text(encoding="utf-8")]
    w = Path(".github/workflows/ganadoras.yml").read_text(encoding="utf-8"); assert "secrets." not in w and "HEAD:sombra-ganadoras" in w and "HEAD:main" not in w and "if: github.event_name != 'push'" in w
