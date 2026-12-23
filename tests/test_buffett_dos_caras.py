"""23/12: la ficha de Buffett cuenta las dos caras de la historia y no repite el +5,2% que no se confirmó."""
from pathlib import Path
import pytest
from mesa.agentes import biblioteca as B

SI = {k: True for k in B.FOSO}


def q(foso, margen):
    return {"senales": SI, "cumple": 8, "evaluadas": 8, "foso": foso, "margen_pct": margen, "crec_pct": 5.0}


@pytest.mark.parametrize("margen", [40, 10, -30, None])
def test_foso_dos_caras(margen):
    t = B.frase_buffett(q(True, margen))
    assert "entre 1963 y 2008" in t and "desde 2009 quedó abajo" in t and "no decide" in t
    assert not any(v in t for v in ("5,2%", "57 de cada", "54 de cada", "margen de seguridad"))


def test_sin_foso_no_cita_historia():
    assert "1963" not in B.frase_buffett(q(False, 10))


def test_resumen_sin_margen_de_seguridad():
    assert "margen de seguridad" not in B.resumen_buffett(q(True, 40))


def test_la_biblioteca_no_repite_el_dato_viejo():
    for n in ("buffettologia", "cartas_de_buffett", "las_5_reglas_para_invertir", "la_sabiduria_de_buffett_y_munger", "quality_investing"):
        assert "+5,2%" not in (Path(B.RAIZ) / "config" / "biblioteca" / f"{n}.yaml").read_text(encoding="utf-8"), n


def test_la_frase_vieja_guardada_se_rearma():
    class A:
        def get(self, k, d=None): return {"KO": {"buffett": q(True, 10), "frase_buffett": "57 de cada 100 años (+5,2%)"}} if k == B.CLAVE else d
    t = B.de(A(), "KO")
    assert "entre 1963 y 2008" in t and "5,2%" not in t
