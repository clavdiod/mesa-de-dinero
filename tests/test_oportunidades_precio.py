"""18/12: las oportunidades confirmadas dicen si el precio está bien o no vale la pena."""
import math
from types import SimpleNamespace

from mesa.agentes import oportunidades as op
from mesa.nucleo.modelos import Senal


def _velas(n=300, base=100.0, sube=0.002):
    out, p = [], base
    for i in range(n):
        p *= 1 + sube + 0.015 * math.sin(i / 3)
        out.append({"fecha": f"d{i}", "apertura": p, "maximo": p * 1.01, "minimo": p * 0.99, "cierre": p, "volumen": 1000})
    return out


def test_conclusion_cara_da_precio_razonable():
    f = {"veredicto": "cara", "entrada_cara": ["la entrada está en el 95% más alto de su rango de 3 meses"], "entrada_mejor": 90.0,
         "historia": {"casos": 20, "mediana_pct": 1.0, "arriba": 55, "llega_obj": 20, "toca_stop": 30}}
    c = op.conclusion(f, 100.0, 1.6)
    assert c["vale"] is False and "Cara" in c["titulo"] and "90" in c["titulo"] and "10,0% más abajo" in c["titulo"]
    assert "95% más alto" in c["texto"] and "1,6%" in c["texto"]


def test_conclusion_acompanan_pero_no_paga_comision():
    f = {"veredicto": "acompañan", "historia": {"casos": 20, "mediana_pct": 1.0, "arriba": 55, "llega_obj": 40, "toca_stop": 20}}
    assert op.conclusion(f, 100.0, 1.6)["vale"] is None
    f["historia"]["mediana_pct"] = 4.0
    assert op.conclusion(f, 100.0, 1.6)["vale"] is True


def test_sin_ficha():
    assert op.conclusion(None, 100.0, 1.6)["vale"] is None


def test_revisar_precio_agrega_analisis_y_ordena(monkeypatch):
    velas = _velas()
    precio = velas[-1]["cierre"]
    ctx = SimpleNamespace(titulo=lambda tk: {"ultimo": precio, "venta": precio, "compra": precio, "grupo": "acciones"},
                          cache=SimpleNamespace(velas=lambda tk: velas), extra={}, riesgo_pais={"valor": 600}, hora="13:00")
    plan = {"ticker": "AAA", "entrada": precio, "stop": precio * 0.94, "objetivo": precio * 1.15, "vence": "2027-01-01"}
    ops = {"corto": [{"ticker": "AAA", "plan": dict(plan), "mesa": {"aprobada": True}},
                     {"ticker": "BBB", "plan": dict(plan), "mesa": {"aprobada": False}}], "mediano": []}
    sen = {"AAA": [Senal("hechos_emisor", "AAA", -1, 0.6, "Hecho relevante en contra")]}
    out = op.revisar_precio(ctx, None, ops, sen)
    a = next(o for o in out["corto"] if o["ticker"] == "AAA")
    assert a["precio"]["titulo"] and a["precio"]["ficha"]
    assert "precio" not in next(o for o in out["corto"] if o["ticker"] == "BBB")


def _o(**kw):
    return {"ticker": "TECO2", "setup": "Quiebre con volumen", "plan": {"entrada": 4002.5, "stop": 3764.11, "objetivo": 4598.48}, **kw}


def test_decidir_quiebre_que_volvio_abajo_es_esperar():
    """18/12 TECO2: rompió 3.985, tocó 4.037 y volvió a 3.965: no es comprar, es esperar que cierre arriba."""
    d = op.decidir(_o(nivel_quiebre=3985.0), {"vale": True, "titulo": "✅"}, 3965.0)
    assert d["accion"] == "esperar" and "3.985" in d["cuando"] and d["titulo"] == "⏳ ESPERAR"


def test_decidir_dudosa_dice_el_numero_en_contra():
    c = op.conclusion({"veredicto": "dudosos", "alertas": ["el RSI está en 78: muy comprada"]}, 4000.0, 1.8)
    d = op.decidir(_o(), c, 4000.0)
    assert d["accion"] == "esperar" and "RSI" in d["motivo"]


def test_decidir_compras_grandes_dijo_no_entrar():
    d = op.decidir(_o(), {"vale": True}, 4000.0, {"hora": "12:00", "motivos": ["pegada a un techo"]})
    assert d["accion"] == "esperar" and "no entrar" in d["motivo"] and "techo" in d["motivo"]


def test_decidir_cara_y_en_contra():
    assert op.decidir(_o(), {"vale": False, "mejor": 3800.0, "titulo": "❌ Cara"}, 4000.0)["accion"] == "esperar"
    assert op.decidir(_o(), {"vale": False, "titulo": "❌ No vale la pena: los números no acompañan"}, 4000.0)["accion"] == "no_comprar"


def test_decidir_comprar_y_precio_ya_escapado():
    assert op.decidir(_o(), {"vale": True}, 4000.0)["accion"] == "comprar"
    d = op.decidir(_o(), {"vale": True}, 4100.0)
    assert d["accion"] == "esperar" and "2,4%" in d["motivo"]
