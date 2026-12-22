"""22/12: el cierre se cayó por un 500 de KV al anotar los CEDEARs sin historial, y por data912 contestando un objeto."""
import pytest
import requests

from mesa.datos import gratis
from mesa.datos.cache import CacheHistorico
from mesa.nucleo import almacen as alm
from mesa.nucleo.almacen import AlmacenLocal


class _Alm(AlmacenLocal):
    falla = False
    n = 0

    def put(self, clave, valor):
        if clave.startswith("cache/sin_historial/"):
            self.n += 1
            if self.falla:
                raise requests.HTTPError("500")
        super().put(clave, valor)


def test_sin_historial_espacia_y_guarda_todo(tmp_path, monkeypatch):
    monkeypatch.setattr(gratis, "historial_cedear", lambda *_: [])
    a = _Alm(tmp_path)
    c = CacheHistorico(a)
    tks = [f"T{i}" for i in range(20)]
    for t in tks:
        c.asegurar_cedear(t, 100.0)
    assert a.n == 1
    c.guardar()
    assert a.n == 2
    monkeypatch.setattr(gratis, "historial_cedear", lambda *_: pytest.fail("no debía pedir"))
    c2 = CacheHistorico(a)
    for t in tks:
        assert c2.asegurar_cedear(t, 100.0) == []


def test_si_kv_falla_no_tira_el_cierre(tmp_path, monkeypatch):
    monkeypatch.setattr(gratis, "historial_cedear", lambda *_: [])
    a = _Alm(tmp_path)
    a.falla = True
    c = CacheHistorico(a)
    assert c.asegurar_cedear("BBV", 100.0) == []
    c.guardar()


@pytest.mark.parametrize("codigos,ok", [([500, 200], True), ([500, 500, 500], False)])
def test_put_reintenta(monkeypatch, codigos, ok):
    monkeypatch.setattr(alm.time, "sleep", lambda *_: None)
    a = alm.AlmacenWorker("https://x.test", "t")
    cods = list(codigos)

    def put(*_, **__):
        r = requests.Response()
        r.status_code = cods.pop(0)
        return r
    monkeypatch.setattr(a.s, "put", put)
    if ok:
        a.put("k", 1)
        assert a.escrituras == 1
    else:
        with pytest.raises(requests.HTTPError):
            a.put("k", 1)
    assert not cods


def test_data912_objeto_en_vez_de_lista(monkeypatch):
    monkeypatch.setattr(gratis, "_json", lambda *_: {"error": "not found"})
    assert gratis.data912_historial("cedears", "ZZZ", 1.0) == []
