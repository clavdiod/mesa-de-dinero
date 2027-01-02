"""02/01/2027: en diciembre quedan guardados los feriados del año que viene, que el reloj del Worker lee y no crea."""
from datetime import date

from mesa.nucleo import reloj


class _Alm(dict):
    def put(self, k, v):
        self[k] = v


class _Resp:
    def __init__(self, fechas):
        self.fechas = fechas

    def raise_for_status(self):
        pass

    def json(self):
        return [{"fecha": f} for f in self.fechas]


def _red(monkeypatch, fechas):
    pedidos = []
    monkeypatch.setattr(reloj.requests, "get", lambda url, timeout: (pedidos.append(url), _Resp(fechas))[1])
    return pedidos


def test_en_diciembre_guarda_el_anio_siguiente(monkeypatch):
    _red(monkeypatch, ["2027-01-01", "2027-02-08"])
    a = _Alm()
    reloj.preparar_feriados_siguientes(date(2026, 12, 30), a)
    assert {"2027-01-01", "2027-02-08"} <= set(a["ref/feriados_2027"])


def test_suma_los_que_se_agregan_despues(monkeypatch):
    a = _Alm({"ref/feriados_2027": ["2027-01-01"]})
    _red(monkeypatch, ["2027-01-01", "2027-03-26"])
    reloj.preparar_feriados_siguientes(date(2026, 12, 30), a)
    assert "2027-03-26" in a["ref/feriados_2027"]


def test_lista_vacia_no_se_guarda(monkeypatch):
    _red(monkeypatch, [])
    a = _Alm()
    reloj.preparar_feriados_siguientes(date(2026, 12, 1), a)
    assert a == {}


def test_fuera_de_diciembre_no_consulta(monkeypatch):
    pedidos = _red(monkeypatch, ["2028-01-01"])
    reloj.preparar_feriados_siguientes(date(2027, 1, 4), _Alm())
    assert not pedidos
