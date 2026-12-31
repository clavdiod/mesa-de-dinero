"""31/12/2026: cuánto cuesta entrar y salir hoy, a la vista en la tarjeta. Solo informa."""
from mesa.agentes import tamano


class Ctx:
    extra, dolares, cache = {}, {}, None
    def __init__(self, t, hora="12:00"): self.t, self.hora = t, hora
    def titulo(self, tk): return self.t


def papel(c=5000, v=5010, cant=1000, **k):
    return {"grupo": "acciones", "compra": c, "venta": v, "puntas_venta": [{"precio": v, "cantidad": cant}], **k}


def p(cant=100): return {"ticker": "GGAL", "plan": {"entrada": 5010}, "cantidad_sugerida": cant, "decision": "pendiente"}


def test_suma_comision_y_puntas():
    x = tamano.costo_puntas(Ctx(papel()), p())
    assert x["spread_pct"] == 0.2 and x["costo_pct"] == 1.4 and not x["alerta"]
    assert "1,4%, unos $7.014 en tu orden" in x["texto"] and "1,2% de comisión y 0,2% por las puntas" in x["texto"]


def test_avisa_si_la_orden_no_entra_en_la_punta():
    x = tamano.costo_puntas(Ctx(papel(cant=30)), p())
    assert x["alerta"] and "venden 30 y tu orden es de 100" in x["texto"]
    assert not tamano.costo_puntas(Ctx(papel(cant=100)), p())["alerta"]
    assert not tamano.costo_puntas(Ctx(papel(cant=0)), p())["alerta"]  # el panel no trajo la cantidad


def test_sin_puntas_o_fuera_de_hora_no_inventa():
    for ctx in (Ctx(papel(c=None)), Ctx(papel(), "17:30"), Ctx(papel(c=5020)), Ctx(None)):
        x = tamano.costo_puntas(ctx, p())
        assert x["costo_pct"] is None and "no se pudo leer" in x["texto"]


def test_bono_cada_100_y_dolares():
    x = tamano.costo_puntas(Ctx(papel(90_000, 90_900, grupo="soberanos")), {"ticker": "AL30", "cantidad_sugerida": 100})
    assert "$2.000 en tu orden" in x["texto"]  # 100 nominales = $90.900; 2,2%
    x = tamano.costo_puntas(Ctx(papel(10, 10.1, moneda="dolar_Estadounidense")), p())
    assert "en tu orden" not in x["texto"].split(":")[0]


def test_no_cambia_nada_mas():
    e = p(); r = tamano.anotar_costo(Ctx(papel(cant=1)), e)
    assert {k: r[k] for k in e} == e and set(r) - set(e) == {"costo_puntas"}
