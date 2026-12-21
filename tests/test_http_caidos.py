"""21/12/2026: api.nasdaq.com colgado trababa la ronda (5 min por pedido, corte a los 12 min sin avisos)."""
import requests

from mesa.nucleo import http


def _sesion_falsa(monkeypatch, ex):
    llamadas = []

    def pedir(self, method, url, *a, **kw):
        llamadas.append(url)
        raise ex
    monkeypatch.setattr(requests.Session, "request", pedir)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return llamadas


def test_host_que_no_contesta_se_saltea(monkeypatch):
    http._CAIDOS.clear()
    llamadas = _sesion_falsa(monkeypatch, requests.exceptions.ConnectionError(
        "Max retries exceeded (Caused by ReadTimeoutError(\"Read timed out. (read timeout=25)\"))"))
    s = http.sesion(cortar_caidos=True)
    for sym in ("NBIS", "NVDA", "MELI"):
        try:
            s.get(f"https://api.nasdaq.com/api/company/{sym}/earnings-surprise", timeout=25)
        except requests.exceptions.ConnectionError:
            pass
    assert len(llamadas) == 1  # el primero no contesta; los demás ni se piden
    assert "api.nasdaq.com" in http._CAIDOS
    http._CAIDOS.clear()


def test_read_timeout_directo_tambien(monkeypatch):
    http._CAIDOS.clear()
    llamadas = _sesion_falsa(monkeypatch, requests.exceptions.ReadTimeout("Read timed out"))
    s = http.sesion(cortar_caidos=True)
    for _ in range(2):
        try:
            s.get("https://api.nasdaq.com/x")
        except requests.exceptions.RequestException:
            pass
    assert len(llamadas) == 1
    http._CAIDOS.clear()


def test_corte_puntual_se_reintenta_y_no_marca(monkeypatch):
    http._CAIDOS.clear()
    llamadas = _sesion_falsa(monkeypatch, requests.exceptions.ConnectionError("Connection reset by peer"))
    s = http.sesion(cortar_caidos=True)
    try:
        s.get("https://query2.finance.yahoo.com/x")
    except requests.exceptions.ConnectionError:
        pass
    assert len(llamadas) == 3 and not http._CAIDOS


def test_almacen_e_iol_no_cortan(monkeypatch):
    http._CAIDOS.clear()
    llamadas = _sesion_falsa(monkeypatch, requests.exceptions.ConnectionError("Read timed out"))
    s = http.sesion()  # KV e IOL: sin corte, como antes
    for _ in range(2):
        try:
            s.get("https://mesa.workers.dev/api/x")
        except requests.exceptions.ConnectionError:
            pass
    assert len(llamadas) == 6 and not http._CAIDOS


def test_precios_eeuu_no_vuelve_a_nasdaq(monkeypatch):
    """21/12: el cierre perdía 12 s por CEDEAR (39 seguidos) esperando a Nasdaq."""
    from mesa.datos import gratis
    http._CAIDOS.clear()
    pedidos = []

    def get(url, **kw):
        pedidos.append(url)
        if "nasdaq" in url:
            raise requests.exceptions.ReadTimeout("Read timed out. (read timeout=12)")
        raise requests.exceptions.ConnectionError("sin red en la prueba")
    monkeypatch.setattr(gratis._S_RAPIDA, "get", get)
    gratis.precios_eeuu("BRKB")
    gratis.precios_eeuu("DISN")
    assert sum("nasdaq" in u for u in pedidos) == 1
    http._CAIDOS.clear()
