"""02/01/2027: la lección de la semana rota entre todos los libros, y cada ficha de la Biblioteca está completa."""
from mesa.agentes import biblioteca as B


def _salen(situaciones):
    n = sum(len(lb["ideas"]) for lb in B.libros())
    return [B.leccion(situaciones, s) for s in range(n)]


def test_todas_las_fichas_se_leen_y_estan_completas():
    archivos = list((B.RAIZ / "config" / "biblioteca").glob("*.yaml"))
    libros = B.libros()
    assert len(libros) == len(archivos)
    for lb in libros:
        assert lb["titulo"] and lb["autor"] and lb["ideas"], lb["archivo"]
        for i in lb["ideas"]:
            assert all(i.get(k) for k in ("clave", "idea", "en_criollo", "en_la_mesa", "situaciones")), (lb["archivo"], i.get("clave"))


def test_con_caida_fuerte_rota_y_siempre_encaja():
    xs = _salen(["caida_fuerte"])
    assert all("caida_fuerte" in x["situaciones"] for x in xs)
    esperados = {lb["titulo"] for lb in B.libros() if any("caida_fuerte" in i["situaciones"] for i in lb["ideas"])}
    assert {x["libro"] for x in xs} == esperados
    assert xs[0]["libro"] != xs[1]["libro"]


def test_sin_situacion_pasan_todos_los_libros_en_un_anio():
    libros = {lb["titulo"] for lb in B.libros()}
    assert {x["libro"] for x in _salen([])[:len(libros)]} == libros


def test_situacion_desconocida_igual_ensena():
    assert B.leccion(["no_existe"], 3)
