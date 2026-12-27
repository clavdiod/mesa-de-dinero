"""La memoria de cosas que no funcionaron: completa, sin repetidos y con el documento al día."""
from datetime import date

from scripts import armar_memoria as M


def test_cada_idea_esta_completa_y_no_se_repite():
    xs = M.leer()
    assert all(all(str(x.get(c) or "").strip() for c in M.CAMPOS) for x in xs)
    assert all(date.fromisoformat(str(x["fecha"])) for x in xs)
    assert {x["estado"] for x in xs} <= {"no funcionó", "no se pudo probar", "falta el resultado"}
    assert len({x["idea"] for x in xs}) == len(xs)


def test_el_documento_esta_al_dia():
    assert (M.RAIZ / "MEMORIA_NO_FUNCIONARON.md").read_text(encoding="utf-8") == M.texto(M.leer())


def test_buscar_ignora_tildes_y_mayusculas():
    assert any("clímax" in x["idea"] for x in M.buscar(["CLIMAX", "volumen"])) and not M.buscar(["zzzz"])
