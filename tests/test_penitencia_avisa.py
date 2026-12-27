"""27/12: la penitencia (2 ideas perdidas seguidas) avisa, no frena, y nunca tapa la alarma de venta."""
from datetime import date

from mesa.agentes import proyeccion, seguimiento_cartera
from mesa.nucleo import protecciones
from tests.conftest import serie

PEN = {"GGAL": {"hasta": "2026-12-30", "motivo": "x"}}


def _ficha(precio, pen):
    vs = serie(120)
    compra = vs[-1]["cierre"]
    cart = [{"ticker": "GGAL", "cantidad": 10, "precio": compra, "fecha": "2026-12-21",
             "alertas": [{"id": "s", "tipo": "baja", "nivel": round(compra * .92, 2), "nota": "Alarma de venta"}]}]
    proy = proyeccion.para_cartera(cart, lambda t: {"ultimo": compra * precio, "grupo": "acciones"}, lambda t: vs, {}, [], {}, {}, [], [], pen, hora="12:00")
    return proy["GGAL"], seguimiento_cartera.armar(cart, proy, {}, [], [], {}, {}, date(2026, 12, 28), "12:00")[0]["GGAL"]


def test_tocar_la_alarma_dice_vender_aunque_el_papel_venga_de_perder():
    x, g = _ficha(.90, PEN)
    assert x["consejo"] == "Vender" and "2 últimas ideas" in x["motivo"]
    assert g["sugerida"] == "vender_todo" and g["titular"].startswith("VENDER")


def test_el_aviso_no_cambia_el_consejo():
    for p in (.90, .97, 1.0, 1.04, 1.3):
        (a, ga), (b, gb) = _ficha(p, None), _ficha(p, PEN)
        assert a["consejo"] == b["consejo"] and ga["sugerida"] == gb["sugerida"] and ga["titular"] == gb["titular"]


def test_dos_perdidas_seguidas_dejan_un_aviso_que_no_dice_afuera():
    p = [{"ticker": "GGAL", "seguimiento": {"estado": "stop", "fecha_cierre": f, "r_neto": -1.0}} for f in ("2026-12-10", "2026-12-23")]
    m = protecciones.evaluar(p, date(2026, 12, 28))["penitencia"]["GGAL"]["motivo"]
    assert "no frena" in m and "Fuera" not in m
    assert not protecciones.evaluar(p[:1], date(2026, 12, 28))["penitencia"]
