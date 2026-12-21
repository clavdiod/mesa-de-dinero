"""Sesión HTTP con reintentos ante cortes de red momentáneos (conexión cerrada, 502/503/504)."""
from __future__ import annotations

from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Hosts que en esta corrida ya no contestaron a tiempo (21/12: api.nasdaq.com colgado; cada pedido gastaba
# 25 s × 4 intentos × 3 vueltas ≈ 5 min y la ronda se cortaba a los 12 min sin avisar nada).
_CAIDOS: set[str] = set()


def _host(url) -> str:
    try:
        return (urlsplit(str(url)).hostname or "").lower()
    except Exception:
        return ""


def _es_demora(ex: Exception) -> bool:
    """True si el error fue por tiempo (no contestó), no por un corte puntual de la conexión."""
    if isinstance(ex, requests.exceptions.Timeout):
        return True
    txt = f"{type(ex).__name__} {ex}"
    return "Timeout" in txt or "timed out" in txt


class HostCaido(requests.exceptions.ConnectionError):
    """El host ya no contestó a tiempo en esta corrida: no se le vuelve a pedir."""


class _Sesion(requests.Session):
    """Además de los reintentos de urllib3: si la respuesta se corta a mitad de camino (ChunkedEncodingError,
    pasa con KV/IOL de vez en cuando), se vuelve a pedir hasta 2 veces. Antes eso tiraba la ronda entera (30/10 15:00).
    Con `cortar_caidos`, un host que no contesta a tiempo queda marcado y no se le vuelve a pedir en la corrida."""
    cortar_caidos = False

    def request(self, method, url, *a, **kw):
        import time
        host = _host(url)
        if self.cortar_caidos and host in _CAIDOS:
            raise HostCaido(f"{host} no contestó antes en esta ronda: se saltea")
        for i in range(3):
            try:
                return super().request(method, url, *a, **kw)
            except (requests.exceptions.ChunkedEncodingError, requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as ex:
                if self.cortar_caidos and _es_demora(ex):
                    _CAIDOS.add(host)
                    print(f"[http] {host} no contesta a tiempo: se saltea por el resto de la ronda")
                    raise
                if i == 2 or isinstance(ex, requests.exceptions.Timeout):
                    raise
                time.sleep(1.5 * (i + 1))


def sesion(reintentos: int = 3, metodos=("GET", "PUT", "HEAD"), cortar_caidos: bool = False) -> requests.Session:
    s = _Sesion()
    s.cortar_caidos = cortar_caidos
    # Con cortar_caidos, una lectura que no llega se reintenta una sola vez (antes 3: 4 × 25 s por pedido).
    r = Retry(total=reintentos, connect=reintentos, read=1 if cortar_caidos else reintentos, backoff_factor=1.5,
              status_forcelist=(502, 503, 504), allowed_methods=frozenset(metodos), raise_on_status=False)
    s.mount("https://", HTTPAdapter(max_retries=r))
    s.mount("http://", HTTPAdapter(max_retries=r))
    return s
