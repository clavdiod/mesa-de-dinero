"""22/12: con la prueba corregida, Graham informa pero no propone compras; Lynch sigue proponiendo por su propia regla."""
from mesa.agentes.posiciones import de_libros
from mesa.agentes import biblioteca


class A:
    def __init__(self, d): self.d = d
    def get(self, k, defecto=None): return self.d.get(k, defecto)


def test_graham_solo_no_propone():
    x = {"ev": {"cumple": 7, "margen_pct": 60}, "frase": "g"}
    assert de_libros(A({"biblioteca/graham": {"AAA": x}})) == []


def test_lynch_sigue():
    x = {"ev": {"cumple": 7, "margen_pct": 60}, "lynch": {"categoria": "solida", "caja_neta_pct": 15, "deuda_patrimonio": 0.1}, "frase_lynch": "l"}
    assert [c["tipo"] for c in de_libros(A({"biblioteca/graham": {"AAA": x}}))] == ["lynch"]


def test_la_ficha_dice_el_dato_corregido():
    crit = dict.fromkeys(("tamano", "solidez", "deuda", "estabilidad", "dividendos", "crecimiento", "precio"), True)
    t = biblioteca.frase({"cumple": 7, "criterios": crit, "margen_pct": 10})
    assert "53 de cada 100" in t and "60 de cada 100" not in t


def test_la_frase_guardada_vieja_no_se_muestra():
    crit = dict.fromkeys(("tamano", "solidez", "deuda", "estabilidad", "dividendos", "crecimiento", "precio"), True)
    x = {"ev": {"cumple": 7, "criterios": crit, "margen_pct": 10}, "frase": "le ganaron al S&P 60 de cada 100 años"}
    assert "60 de cada 100" not in biblioteca.de(A({"biblioteca/graham": {"AAA": x}}), "AAA")
