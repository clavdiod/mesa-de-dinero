"""23/12/2026: tope por posición en el Comité y aviso de liquidez."""
import pytest

from mesa.agentes import tamano


class Cache:
    def __init__(self, v): self.v = v
    def velas(self, tk): return self.v


class Ctx:
    def __init__(self, t=None, mep=None, velas=None):
        self.t, self.extra, self.dolares, self.cache = t or {}, {"mep_al30": mep}, {}, Cache(velas or [])
    def titulo(self, tk): return self.t.get(tk)


ACC = {"GGAL": {"grupo": "acciones"}}
CAP = {"monto_ars": 1_000_000, "tope_posicion_pct": 25}


def velas(vols, **k):
    return [{"fecha": f"2026-11-{i + 1:02d}", "cierre": 100, "volumen": v, **k} for i, v in enumerate(vols)]


def test_stop_cercano_se_recorta():
    cant, txt = tamano.tope_cantidad(Ctx(ACC), "GGAL", 500, 1000, CAP)  # 500.000 = 50% del capital
    assert cant == 250 and "de 500 a 250" in txt and "25%" in txt


def test_justo_en_el_tope_no_toca():
    assert tamano.tope_cantidad(Ctx(ACC), "GGAL", 250, 1000, CAP) == (250, None)


def test_sin_tope_cargado_usa_25():
    assert tamano.tope_cantidad(Ctx(ACC), "GGAL", 500, 1000, {"monto_ars": 1_000_000})[0] == 250


def test_una_unidad_pasa_el_tope():
    cant, txt = tamano.tope_cantidad(Ctx(ACC), "GGAL", 3, 400_000, CAP)
    assert cant == 0 and "Una sola unidad" in txt


def test_bono_cotiza_cada_100():
    ctx = Ctx({"AL30": {"grupo": "soberanos"}})
    assert tamano.tope_cantidad(ctx, "AL30", 500, 90_000, CAP)[0] == 277  # 900 pesos por nominal


def test_en_dolares_pasa_por_el_mep():
    t = {"AAPLD": {"grupo": "cedears", "moneda": "dolar_Estadounidense"}}
    assert tamano.tope_cantidad(Ctx(t, 1500), "AAPLD", 100, 10, CAP)[0] == 16
    cant, txt = tamano.tope_cantidad(Ctx(t), "AAPLD", 100, 10, CAP)
    assert cant == 100 and "falta el dólar MEP" in txt  # si no se puede controlar, se dice


@pytest.mark.parametrize("cant,alerta,fuerte", [(200, False, False), (201, True, False), (499, True, False), (500, True, True)])
def test_umbrales_de_liquidez(cant, alerta, fuerte):
    x = tamano.liquidez(velas([10_000] * 20), cant)
    assert x["alerta"] is alerta and bool(x.get("fuerte")) is fuerte
    assert ("MUY POCA LIQUIDEZ" in x["texto"]) is fuerte


def test_un_dia_raro_no_infla_lo_normal():
    x = tamano.liquidez(velas([1_000] * 19 + [5_000_000]), 50)
    assert x["pct"] == 5 and x["alerta"] and "serían 20 unidades" in x["texto"]


def test_sin_historia_lo_dice_y_no_alerta():
    assert "sin dato suficiente" in tamano.liquidez(velas([1000] * 9), 10)["texto"]
    assert tamano.liquidez(velas([1000] * 20, fuente="mae"), 10)["pct"] is None
    assert tamano.liquidez(velas([1000] * 20), None) is None


def test_hoy_no_cuenta():
    v = velas([1000] * 20) + [{"fecha": "2026-12-23", "volumen": 1}]
    assert tamano.liquidez(v, 10, "2026-12-23")["pct"] == 1


def test_anotar_no_cambia_plan_ni_cantidad():
    p = {"ticker": "GGAL", "plan": {"entrada": 100}, "cantidad_sugerida": 500}
    r = tamano.anotar(Ctx(ACC, velas=velas([1000] * 20)), p)
    assert r["liquidez"]["alerta"] and {k: r[k] for k in p} == p


# ---------- de punta a punta: una propuesta del Comité dentro de una ronda ----------
def test_ronda_completa_recorta_y_avisa(almacen, monkeypatch):
    from mesa import ronda
    from mesa.agentes import auditor, comite, ficha_frio
    monkeypatch.setattr(ficha_frio, "ficha", lambda *a, **k: {"veredicto": "acompañan"})
    monkeypatch.setattr(ficha_frio, "texto", lambda f: "")
    monkeypatch.setattr(ficha_frio, "motivo_corto", lambda *a, **k: "")
    monkeypatch.setattr(auditor, "auditar_propuestas", lambda nuevas, *a, **k: (nuevas, []))
    elegido = {"id": "x1", "ticker": "GGAL", "sector": "bancos", "puntaje": 1.0, "senales": [], "riesgo": {"ok": True, "r_neto": 2.0},
               "plan": {"ticker": "GGAL", "lado": "compra", "entrada": 1000.0, "stop": 985.0, "objetivo": 1200.0, "tamano_r": 1.0,
                        "vence": "2027-02-01"}}
    monkeypatch.setattr(comite, "decidir", lambda *a, **k: ([dict(elegido)], []))
    almacen.put("usuario/capital", {"monto_ars": 1_000_000, "riesgo_pct": 1.5, "tope_posicion_pct": 25})
    vs = [{"fecha": f"2026-0{m}-{d:02d}", "apertura": 1000, "maximo": 1010, "minimo": 990, "cierre": 1000, "volumen": 5000}
          for m in (3, 4, 5) for d in range(1, 29)]
    almacen.put("cache/lote/G", {"GGAL": vs})
    almacen.put("cache/indice", {"GGAL": {"desde": vs[0]["fecha"], "hasta": vs[-1]["fecha"], "ruedas": len(vs)}})
    ronda.correr(simular=True, forzar=True)
    p = next(x for x in almacen.get("registro/propuestas") if x["ticker"] == "GGAL")
    # sin tope: $15.000 de riesgo / $15 por acción = 1.000 acciones = $1.000.000, todo el capital
    assert p["cantidad_sugerida"] == 250 and "de 1.000 a 250" in p["tope_posicion"]
    assert p["liquidez"]["alerta"] and p["liquidez"]["pct"] == 5
    assert "Entrar y salir" in p["costo_puntas"]["texto"]  # 31/12: llega a la propuesta guardada
