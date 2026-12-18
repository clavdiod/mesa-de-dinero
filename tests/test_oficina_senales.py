"""18/12 (Clau: "¿está ok que haya 16 callados?"): el recorte de señales de ui/estado no tiene que dejar afuera a nadie."""
from mesa.nucleo.modelos import Senal
from mesa.ronda import _senales_ui


def _s(ag, i, f=0.5):
    return Senal(ag, f"T{i}", 1, f, "x")


def test_todos_los_que_hablaron_quedan_a_la_vista():
    # la ronda de las 11:30 del 18/12: Fuerza relativa, Historiador y Técnico llenaban el cupo de 300
    sen = ([_s("fuerza_relativa", i) for i in range(144)] + [_s("historiador", i) for i in range(70)]
           + [_s("tecnico", i) for i in range(37)] + [_s("ministro", i) for i in range(32)]
           + [_s(a, i) for a in ("economista", "wallstreet", "cripto", "panico", "adr", "anticipo") for i in range(20)])
    out = _senales_ui(sen)
    assert len(out) == 300
    assert {s.agente for s in out} == {s.agente for s in sen}
    assert [sen.index(s) for s in out] == sorted(sen.index(s) for s in out)  # mismo orden


def test_se_queda_con_las_mas_fuertes_de_cada_uno():
    sen = [_s("a", i, f=i / 100) for i in range(10)] + [_s("b", 0)]
    out = _senales_ui(sen, tope=4)
    assert [s.ticker for s in out if s.agente == "a"] == ["T7", "T8", "T9"]
    assert any(s.agente == "b" for s in out)


def test_sin_recorte_si_entran():
    sen = [_s("a", i) for i in range(5)]
    assert _senales_ui(sen) == sen


def test_definida_antes_del_main():
    # 18/12 11:50: estaba debajo del `if __name__ == "__main__"` y la ronda (python -m mesa.ronda) cayó con NameError
    import inspect
    import mesa.ronda as r
    src = inspect.getsource(r)
    assert src.index("def _senales_ui(") < src.index('if __name__ == "__main__":')
