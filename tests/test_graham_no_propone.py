"""22 y 23/12: con las pruebas corregidas, Graham, Lynch y Greenblatt informan pero no proponen compras."""
import inspect
from mesa.agentes import biblioteca, posiciones, ranking


class A:
    def __init__(self, d): self.d = d
    def get(self, k, defecto=None): return self.d.get(k, defecto)


def test_los_libros_no_proponen():
    assert not hasattr(posiciones, "de_libros")
    assert "biblioteca/graham" not in inspect.getsource(posiciones.proponer)


LY = {"categoria": "robusta", "caja_neta_pct": 15, "deuda_patrimonio": 0.1, "peg": 0.8}


def test_frases_viejas_guardadas_se_rearman():
    x = {"lynch": LY, "frase_lynch": "69 de cada 100 años (+15%)", "calidad": {"ey": 10, "roc": 40, "roe_min": 20, "deuda_patrimonio": 0.1},
         "frase_calidad": "56 de cada 100 años (+3,4%)"}
    t = biblioteca.de(A({"biblioteca/graham": {"AAA": x}}), "AAA")
    assert "49 de cada 100" in t and "51 de cada 100" in t and "53 de cada 100" in t
    assert not any(v in t for v in ("69 de cada", "56 de cada", "54 de cada"))


def test_ranking_no_infla_las_viejas():
    for tipo in ("lynch", "greenblatt", "graham"):
        assert ranking.puntaje({"linea": "posicion", "tipo_posicion": tipo, "resumen_jefe": "tiene caja neta"})["ganancia_mes_pct"] == 1.0


def test_la_ficha_dice_el_dato_corregido():
    crit = dict.fromkeys(("tamano", "solidez", "deuda", "estabilidad", "dividendos", "crecimiento", "precio"), True)
    t = biblioteca.frase({"cumple": 7, "criterios": crit, "margen_pct": 10})
    assert "53 de cada 100" in t and "60 de cada 100" not in t


def test_la_frase_guardada_vieja_no_se_muestra():
    crit = dict.fromkeys(("tamano", "solidez", "deuda", "estabilidad", "dividendos", "crecimiento", "precio"), True)
    x = {"ev": {"cumple": 7, "criterios": crit, "margen_pct": 10}, "frase": "le ganaron al S&P 60 de cada 100 años"}
    assert "60 de cada 100" not in biblioteca.de(A({"biblioteca/graham": {"AAA": x}}), "AAA")
