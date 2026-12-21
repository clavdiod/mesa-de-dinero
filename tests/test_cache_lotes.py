from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import AlmacenDelDia, AlmacenLocal


def _v(f, c):
    return {"fecha": f, "cierre": c, "maximo": c, "minimo": c, "volumen": 1}


def test_historiales_agrupados_por_letra_y_migracion(tmp_path):
    a = AlmacenLocal(tmp_path)
    a.put("cache/diario/AMD", [_v("2026-10-19", 100)])          # formato viejo
    a.put("cache/indice", {"AMD": {"ruedas": 1}})
    c = CacheHistorico(a)
    assert c.velas("AMD")[0]["cierre"] == 100                   # lo lee del formato viejo
    c.agregar("AAPL", [_v("2026-10-20", 200)])
    c.agregar("MSFT", [_v("2026-10-20", 300)])
    c.guardar()
    assert set(a.get("cache/lote/A")) == {"AMD", "AAPL"} and "MSFT" in a.get("cache/lote/M")
    c2 = CacheHistorico(a)
    assert c2.velas("AAPL")[0]["cierre"] == 200 and c2.velas("AMD")[0]["cierre"] == 100


def test_claves_del_dia_van_dentro_del_estado(tmp_path):
    base = AlmacenLocal(tmp_path)
    dia = {"fecha": "2026-10-21"}
    a = AlmacenDelDia(base, dia)
    a.put("adr/fotos/2026-10-21", [1, 2])
    a.put("otra/clave", 5)
    assert dia["adr/fotos/2026-10-21"] == [1, 2] and base.get("adr/fotos/2026-10-21") is None and base.get("otra/clave") == 5


def test_cedear_sin_historial_no_se_repite_en_el_dia(tmp_path, monkeypatch):
    """21/12: si el historial de un CEDEAR no se pudo armar (Nasdaq no contestaba con ANT), no se vuelve a pedir en el día."""
    from mesa.datos import gratis
    llamadas = []
    monkeypatch.setattr(gratis, "historial_cedear", lambda tk, p: llamadas.append(tk) or [])
    a = AlmacenLocal(tmp_path)
    assert CacheHistorico(a).asegurar_cedear("ANT", 1000.0) == []
    assert CacheHistorico(a).asegurar_cedear("ANT", 1000.0) == []   # otra ronda, mismo día: no pide de nuevo
    assert llamadas == ["ANT"]
    monkeypatch.setattr(gratis, "historial_cedear", lambda tk, p: [_v("2026-12-18", 900), _v("2026-12-19", 950), _v("2026-12-21", 1000)])
    assert len(CacheHistorico(a).asegurar_cedear("KO", 1000.0)) == 2   # a otro papel sí lo carga
