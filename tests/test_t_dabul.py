"""30/12: T. Dabul informa el desempate entre CEDEARs ya propuestos y no cambia nada más. Datos inventados."""
import copy
from pathlib import Path

import pytest

from mesa.agentes import t_dabul as T

X = {"fecha": "2027-01-04", "orden": ["V", "KO", "BABA", "NKE", "PFE"] + [f"Z{i}X" for i in range(120)]}
CED = lambda t: str(t).rstrip("DC") in {"V", "KO", "BABA", "NKE", "PFE", "RARO"}
P = lambda t: {"ticker": t, "cantidad_sugerida": 3, "plan": {"stop": 9}, "decision": "pendiente"}


def test_ordena_y_no_toca_nada_mas():
    ps = [P("BABA"), P("GGAL"), P("KO"), P("NKE")]; antes = copy.deepcopy(ps); r = T.anotar_todas(ps, CED, lambda: X)
    assert ps == antes and r[1] == ps[1] and [(q["t_dabul"]["lugar"], q["t_dabul"]["entre"], q["t_dabul"]["puesto"]) for q in (r[0], r[2], r[3])] == [(2, 3, 3), (1, 3, 2), (3, 3, 4)]
    assert {k: v for k, v in r[0].items() if k != "t_dabul"} == ps[0] and "2º de 3" in r[0]["t_dabul"]["texto"] and "0,4 puntos" in r[0]["t_dabul"]["texto"] and not r[0]["t_dabul"]["con_dabul_2"]


def test_cuenta_las_pendientes_de_hoy_sin_repetir_y_la_linea_en_dolares():
    r = T.anotar_todas([P("KOD")], CED, lambda: X, ["KO", "V", "GGAL"])[0]["t_dabul"]
    assert (r["lugar"], r["entre"], r["puesto"]) == (2, 2, 2) and "puntos más" not in r["texto"]  # con 2 no se probó: no se promete número


def test_sola_no_desempata_y_sin_puesto_no_dice_nada():
    assert "no hay con qué desempatar" in T.anotar_todas([P("V")], CED, lambda: X)[0]["t_dabul"]["texto"]
    assert T.anotar_todas([P("RARO")], CED, lambda: X) == [P("RARO")]


def test_sin_cedears_no_pide_datos_y_sin_datos_no_cambia():
    def no(): raise AssertionError
    assert T.anotar_todas([P("GGAL")], CED, no) == [P("GGAL")] and T.anotar_todas([P("KO")], CED, lambda: None) == [P("KO")]


class S:
    def __init__(self, x): self.x = x
    def get(self, *a, **k): return self
    def raise_for_status(self): pass
    def json(self):
        if isinstance(self.x, Exception): raise self.x
        return self.x


@pytest.mark.parametrize("x, hoy, vale", [(X, "2027-01-05", True), (X, "2027-01-20", False), (X, "2027-01-03", False), ({**X, "orden": ["KO"]}, "2027-01-05", False), ({}, "2027-01-05", False), (ValueError(), "2027-01-05", False)])
def test_lee_solo_si_es_fresco_y_completo(x, hoy, vale):
    assert (T.leer(hoy, S(x)) is not None) == vale


def test_va_despues_del_auditor():
    t = Path("mesa/ronda.py").read_text(encoding="utf-8")
    assert t.index("auditar_propuestas") < t.index("t_dabul") < t.index("reg.nuevas(nuevas)")


def test_con_dabul_2_manda_el_orden_de_las_dos_juntas():
    """01/01/2027: la v1 y Dabul 2 juntas; los números de la tarjeta son los de empresas que la teoría no conocía."""
    Y = {**X, "orden_2": ["NKE", "PFE", "BABA", "V", "KO"] + X["orden"][5:]}; r = T.anotar_todas([P("BABA"), P("KO"), P("NKE")], CED, lambda: Y)
    assert [q["t_dabul"]["lugar"] for q in r] == [2, 3, 1] and all(q["t_dabul"]["con_dabul_2"] and "0,5 puntos" in q["t_dabul"]["texto"] for q in r)
    assert "0,8 puntos" in T.anotar_todas([P("BABA")], CED, lambda: Y, ["V", "KO", "NKE", "PFE"])[0]["t_dabul"]["texto"]


def test_si_a_un_candidato_le_falta_dabul_2_se_comparan_todos_con_la_v1():
    Y = {**X, "orden_2": ["NKE", "BABA", "V"] + X["orden"][5:]}; r = T.anotar_todas([P("NKE"), P("KO"), P("BABA")], CED, lambda: Y)
    assert [q["t_dabul"]["lugar"] for q in r] == [3, 1, 2] and not any(q["t_dabul"]["con_dabul_2"] for q in r)
