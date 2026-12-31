"""30/12: el semáforo argentino informa en compras de acciones argentinas y no cambia nada más. Datos inventados."""
import copy
from datetime import date, timedelta
from pathlib import Path

import pytest

from mesa.agentes import semaforo_arg as S

HOY = "2027-01-04"
FE = [(date(2027, 1, 3) - timedelta(days=i)).isoformat() for i in range(400)][::-1]


def adr(paso, n=6): return {t: {f: 100 * (1 + paso) ** i for i, f in enumerate(FE)} for t in S.ADR[:n]}
def rp(paso): return {f: 500 * (1 + paso) ** i for i, f in enumerate(FE)}


@pytest.mark.parametrize("a, r, luces, color, casos", [(.001, -.001, 0, "verde", "8 de cada 100"), (-.001, -.001, 1, "amarillo", "17 de cada 100"),
                                                       (.001, .001, 1, "amarillo", "17 de cada 100"), (-.001, .001, 2, "rojo", "34 de cada 100")])
def test_dos_luces(a, r, luces, color, casos):
    x = S.calcular(adr(a), rp(r), HOY)
    assert (x["luces"], x["color"]) == (luces, color) and casos in x["texto"] and "ni es motivo para vender" in x["texto"]


def test_la_rueda_de_hoy_no_cuenta():
    s = adr(.001)
    for v in s.values(): v[HOY] = 1.0
    assert S.calcular(s, {**rp(-.001), HOY: 9999}, HOY)["color"] == "verde"


def test_sin_un_dato_no_hay_color_y_con_datos_viejos_no_se_usa():
    x = S.calcular(adr(-.001), {}, HOY)
    assert x["color"] is None and "Falta el riesgo país" in x["texto"] and "de cada 100" not in x["texto"]
    assert S.calcular(adr(-.001, n=4), {}, HOY) is None                 # menos de 5 papeles no representan al país
    assert S.calcular(adr(-.001), rp(.001), "2027-01-20") is None       # hace más de 6 días


def test_un_papel_con_precio_roto_no_da_vuelta_el_promedio():
    s = adr(.002, 8); s[S.ADR[0]] = {f: c / (10 if f >= FE[-3] else 1) for f, c in s[S.ADR[0]].items()}
    assert S.calcular(s, rp(-.001), HOY)["color"] == "verde"


class Almacen(dict):
    def put(self, k, v): self[k] = v


def test_una_vez_por_dia_y_solo_si_hay_una_argentina():
    n = []; al = Almacen({"macro/series": {"series": {"riesgo_pais": rp(.001)}}})
    def yahoo(t, r): n.append(t); return [[f, c] for f, c in adr(-.001)["YPF"].items()]
    ps = [{"ticker": "KO", "cantidad_sugerida": 5}, {"ticker": "GGAL", "cantidad_sugerida": 7, "plan": {"stop": 9}}]; antes = copy.deepcopy(ps); dame = lambda: S.del_dia(al, HOY, yahoo)
    assert S.anotar_todas(ps[:1], lambda t: t == "GGAL", dame) == ps[:1] and not n
    x = S.anotar_todas(ps, lambda t: t == "GGAL", dame); S.anotar_todas(ps, lambda t: t == "GGAL", dame)
    assert len(n) == len(S.ADR) and ps == antes and x[0] == ps[0] and x[1]["semaforo_arg"]["color"] == "rojo"
    assert {k: v for k, v in x[1].items() if k != "semaforo_arg"} == ps[1]


def test_si_yahoo_falla_no_rompe():
    def roto(t, r): raise OSError
    assert S.del_dia(Almacen(), HOY, roto) is None and S.anotar({"a": 1}, None) == {"a": 1}


def test_solo_lo_usa_la_ronda_despues_de_cerrar_la_propuesta():
    usan = [p.name for p in Path("mesa").rglob("*.py") if "semaforo_arg" in p.read_text(encoding="utf-8") and p.name != "semaforo_arg.py"]
    t = Path("mesa/ronda.py").read_text(encoding="utf-8")
    assert usan == ["ronda.py"] and t.index("auditar_propuestas") < t.index("semaforo_arg") < t.index("reg.nuevas(nuevas)")
