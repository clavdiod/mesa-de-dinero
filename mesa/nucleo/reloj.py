"""Horario de mercado, feriados y frecuencia adaptativa."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import requests

from .config import config

TZ = ZoneInfo("America/Argentina/Buenos_Aires")


def ahora() -> datetime:
    return datetime.now(TZ)


def _hhmm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def dias_sin_mercado_fijos(anio: int | None = None) -> set[str]:
    """04/12: días sin rueda cargados en config (mercado.dias_sin_mercado), por ejemplo los que avisa Clau."""
    try:
        fijos = {str(x) for x in (config().get("mercado", {}).get("dias_sin_mercado") or [])}
    except Exception:
        return set()
    return {d for d in fijos if anio is None or d.startswith(f"{anio}-")}


def siguiente_habil(d: date) -> date:
    """El mismo día si hay rueda; si no, el próximo. Sin red: fines de semana y los días fijos de config."""
    fijos = dias_sin_mercado_fijos()
    while d.weekday() >= 5 or d.isoformat() in fijos:
        d += timedelta(days=1)
    return d


def feriados(anio: int, almacen=None) -> set[str]:
    """Feriados nacionales. Se guardan en el almacén para no consultarlos de nuevo en el año.

    04/12: siempre suman los días fijos de config; si al almacén le faltan, se agregan (el reloj del Worker lee de ahí)."""
    clave = f"ref/feriados_{anio}"
    fijos = dias_sin_mercado_fijos(anio)
    if almacen is not None:
        guardado = almacen.get(clave)
        if guardado is not None:
            todos = set(guardado) | fijos
            if fijos - set(guardado):
                try:
                    almacen.put(clave, sorted(todos))
                except Exception:
                    pass
            return todos
    fechas: set[str] = set()
    try:
        url = config()["fuentes"]["feriados"].format(anio=anio)
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        fechas = {f["fecha"] for f in r.json() if "fecha" in f}
        if almacen is not None and fechas:
            almacen.put(clave, sorted(fechas | fijos))
    except Exception:
        pass  # si falla, la ronda igual detecta mercado cerrado porque no hay operaciones
    return fechas | fijos


def preparar_feriados_siguientes(hoy: date, almacen) -> set[str]:
    """02/01/2027: en diciembre deja guardados los feriados del año que viene (los relee cada día, por si se agregan).

    El reloj del Worker lee ref/feriados_AAAA pero no lo crea. El 30/12/2026 la lista de 2027 no existía: tomó el 1/1 como
    hábil, creyó que la semana seguía y no mandó el ranking, la capacitación ni el informe semanal."""
    if hoy.month != 12:
        return set()
    anio, clave = hoy.year + 1, f"ref/feriados_{hoy.year + 1}"
    r = requests.get(config()["fuentes"]["feriados"].format(anio=anio), timeout=20)
    r.raise_for_status()
    fechas = {f["fecha"] for f in r.json() if "fecha" in f}
    if not fechas:  # todavía no publicados: no se guarda una lista a medias, mañana se vuelve a probar
        return set()
    guardado = set(almacen.get(clave) or [])
    todos = guardado | fechas | dias_sin_mercado_fijos(anio)
    if todos != guardado:
        almacen.put(clave, sorted(todos))
    return todos


def es_dia_habil(d: date, almacen=None) -> bool:
    if d.weekday() >= 5:
        return False
    return d.isoformat() not in feriados(d.year, almacen)


def en_horario(dt: datetime | None = None) -> bool:
    dt = dt or ahora()
    c = config()["mercado"]
    return _hhmm(c["apertura"]) <= dt.time() <= _hhmm(c["cierre"])


def intervalo_minutos(dt: datetime | None = None) -> int:
    """5 min en la primera y última hora, 10 al mediodía (configurable)."""
    dt = dt or ahora()
    f = config()["frecuencia"]
    t = dt.time()
    if t < time(11, 30):
        return f["primera_hora_min"]
    if t >= time(16, 0):
        return f["ultima_hora_min"]
    return f["mediodia_min"]


def toca_correr(dt: datetime | None = None, factor: int = 1) -> bool:
    """El cron dispara cada 5 min; esto decide si esta ronda corre o se saltea para ahorrar consultas.

    `factor` multiplica el intervalo cuando el presupuesto mensual de IOL viene ajustado.
    Usa minutos desde la apertura para que las rondas queden alineadas aunque el cron se atrase.
    """
    dt = dt or ahora()
    if not en_horario(dt):
        return False
    ap = _hhmm(config()["mercado"]["apertura"])
    minutos = (dt.hour * 60 + dt.minute) - (ap.hour * 60 + ap.minute)
    paso = intervalo_minutos(dt) * max(1, factor)
    # tolerancia de 2 minutos por atrasos del cron
    return (minutos % paso) <= 2
