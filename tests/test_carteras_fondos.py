"""Carteras de los fondos: clases juntas, dólares en pesos, no guardar datos malos y no confundir precio con compra."""
import pytest

from mesa.datos import carteras_fondos as C
from scripts import guardar_carteras as G


def clase(cod, nombre="Fondo", pat=1e9, cartera=(("YPF - D", 50.0), ("Pampa Energía", 30.0)), moneda="Peso Argentino", fecha="2026-12-23"):
    return {"codigoCNV": str(cod), "nombre": nombre, "patrimonio": pat, "moneda": moneda, "fecha": fecha, "tipoRenta": "Renta Variable",
            "composicionCartera": [{"nombre": n, "porcentaje": p} for n, p in cartera]}


def test_las_clases_de_un_fondo_se_suman_y_la_cartera_va_una_vez():
    fs = C.filas({"fondos": [clase(1, "Fondo X - Clase A", 1e9), clase(1, "Fondo X - Clase B", 2e9, cartera=())]}, 1500)
    assert [f["activo"] for f in fs] == ["YPF - D", "Pampa Energía"]
    assert {f["patrimonio_pesos"] for f in fs} == {3e9} and {f["fondo"] for f in fs} == {"Fondo X"}


def test_sin_cartera_queda_registrado_y_sin_patrimonio_se_saltea():
    fs = C.filas({"fondos": [clase(1, cartera=()), clase(2, pat=None)]}, 1500)
    assert C.cuenta(fs) == {"fondos": 1, "con_cartera": 0, "activos": 0}


def test_ida_y_vuelta_y_archivo_estable():
    fs = C.filas({"fondos": [clase(1), clase(2, cartera=())]}, 1500)
    b = C.a_bytes(fs)
    assert C.de_bytes(b) == [f | {"activo": f["activo"] or ""} for f in fs] and b == C.a_bytes(fs)


def test_no_guarda_datos_incompletos():
    bien = C.filas({"fondos": [clase(i) for i in range(1000)]}, 1500)
    assert C.controlar(bien)["fondos"] == 1000
    for malo in ([clase(i) for i in range(100)], [clase(i, cartera=()) for i in range(1000)]):
        with pytest.raises(C.DatosIncompletos):
            C.controlar(C.filas({"fondos": malo}, 1500))
    with pytest.raises(C.DatosIncompletos):
        C.controlar(C.filas({"fondos": [clase(i) for i in range(840)]}, 1500), bien)


def test_una_suba_de_precio_no_es_una_compra_y_una_compra_si():
    antes = C.filas({"fondos": [clase(i, pat=1e9, cartera=(("YPF - D", 50.0), ("Caja", 50.0))) for i in range(9)]}, 1500)
    sube = [clase(i, pat=1.05e9, cartera=(("YPF - D", 55 / 1.05), ("Caja", 50 / 1.05))) for i in range(9)]  # YPF +10%, nadie opera
    r = {x["activo"]: x for x in C.comparar(antes, C.filas({"fondos": sube}, 1500))["activos"]}
    assert abs(r["YPFD"]["neto"]) < .1
    sube[0] = clase(0, pat=1.05e9, cartera=(("YPF - D", 65 / 1.05), ("Caja", 40 / 1.05)))  # uno compra 100 millones
    r = {x["activo"]: x for x in C.comparar(antes, C.filas({"fondos": sube}, 1500))["activos"]}
    assert r["YPFD"]["neto"] == pytest.approx(100, abs=.1) and r["Caja"]["neto"] == pytest.approx(-100, abs=.1)


def test_los_fondos_en_dolares_se_pasan_a_pesos():
    fs = C.filas({"fondos": [clase(i, pat=1e6, moneda="Dólar Estadounidense") for i in range(6)]}, 1500)
    x = C.comparar(fs, fs)
    assert {a["activo"]: a["tenencia"] for a in x["activos"]}["YPFD"] == pytest.approx(6 * 750) and x["sin_cambios"] == 6


def test_clases_en_pesos_y_en_dolares_del_mismo_fondo():
    """El error del ensayo del 28/12: una clase en pesos dentro de un fondo en dólares se multiplicaba por el dólar."""
    fs = C.filas({"fondos": [clase(1, "F - Clase A", 1e6, moneda="Dolar Estadounidense"), clase(1, "F - Clase C", 5e8)]}, 1500)
    assert fs[0]["patrimonio_pesos"] == 2e9 and fs[0]["pct_en_dolares"] == 75.0


def test_descarta_fondos_que_ya_no_informan_y_carteras_absurdas():
    fs = C.filas({"fondos": [clase(1), clase(2, fecha="2020-05-04"), clase(3, cartera=(("X", 7e12),))]}, 1500)
    assert {f["codigo_cnv"] for f in fs} == {"1", "3"} and C.cuenta(fs)["con_cartera"] == 1


def test_si_las_clases_traen_dos_carteras_va_la_que_mas_se_repite():
    v, n = (("YPF - D", 40.0),), (("YPF - D", 45.0),)
    fs = C.filas({"fondos": [clase(1, pat=9e9, cartera=v), clase(1, cartera=n), clase(1, cartera=n)]}, 1500)
    assert [f["porcentaje"] for f in fs] == [45.0]


def test_desaparecer_de_la_lista_no_cuenta_como_venta():
    antes = C.filas({"fondos": [clase(i) for i in range(9)]}, 1500)
    des = C.filas({"fondos": [clase(0, cartera=(("YPF - D", 50.0),))] + [clase(i) for i in range(1, 9)]}, 1500)
    r = {x["activo"]: x for x in C.comparar(antes, des)["activos"]}["PAMP"]
    assert r["neto"] == 0 and r["desaparecen"] == 1


def test_guarda_una_foto_por_dia_y_nunca_la_pisa(tmp_path, monkeypatch):
    j = {"fondos": [clase(i) for i in range(900)]}
    monkeypatch.setattr(G.gratis, "_json", lambda u: j)
    monkeypatch.setattr(G.gratis, "ccl_historico", lambda: {"2026-12-23": 1700.0})
    assert G.main(str(tmp_path)) == 0
    foto = next((tmp_path / "carteras").iterdir())
    b = foto.read_bytes()
    j["fondos"] = j["fondos"][:850]
    assert G.main(str(tmp_path)) == 0 and foto.read_bytes() == b
    assert "primera foto" in (tmp_path / "INFORME.md").read_text(encoding="utf-8")


def test_si_falta_algo_no_deja_nada_guardado(tmp_path, monkeypatch):
    monkeypatch.setattr(G.gratis, "_json", lambda u: {"fondos": [clase(1)]})
    assert G.main(str(tmp_path)) == 1 and not list((tmp_path / "carteras").iterdir()) and not (tmp_path / "indice.json").exists()


def test_un_papel_con_dos_nombres_se_junta():
    antes = C.filas({"fondos": [clase(i) for i in range(6)]}, 1500)
    des = C.filas({"fondos": [clase(i, cartera=(("YPF S.A.", 50.0), ("Pampa Energia S.A.", 30.0), ("Resto de Activos", 20.0))) for i in range(6)]}, 1500)
    r = C.comparar(antes, des)["activos"]
    assert {x["activo"] for x in r} == {"YPFD", "PAMP"} and all(x["neto"] == 0 for x in r)
