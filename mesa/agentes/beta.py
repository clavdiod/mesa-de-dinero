"""Cuánto dependen tus CEDEARs del S&P 500 (26/12/2026, pedido de Clau a partir de la guía de riesgo de Luis Cancino).

- Beta de cada papel = covarianza con SPY / varianza de SPY, con cierres diarios en dólares de la misma cantidad de ruedas.
- Beta de la cartera = promedio de las betas, ponderado por lo que vale hoy cada CEDEAR.
- Peor caída = la mayor baja de máximo a mínimo de los últimos 5 años (cierres diarios).
- Últimas 20 ruedas: cuánto de lo que hicieron tus papeles de hoy lo explica el mercado (beta x S&P) y cuánto es propio.

SOLO INFORMA: no vota, no frena, no cambia cantidades ni alarmas, no entra al debate de la cartera ni al aviso del celular.
Fuente: Yahoo (gratis). Cero consultas a IOL, cero tokens. En dólares: no incluye el movimiento del CCL.

Probado (26/12, scripts/probar_beta.py): 98 papeles, 10 años, carteras al azar de 5. Cuando el S&P cayó 7% o más en 21 ruedas
(19 fechas en 9 tramos), se esperaba -12,0% y fue -11,6%; el tercio de beta más baja (0,71) perdió 8,2% y el de más alta (1,29)
14,4%. Pero cartera por cartera erró 3 puntos lo típico (suponer beta 1 para todas: 3,2) y 1 de cada 10 cayó 5,6 puntos más de
lo esperado. Sirve para saber si tu cartera es más o menos sensible, no para poner un número exacto. La ventana (63 a 504 ruedas)
casi no cambia el resultado: quedó la de un año. Límite: empresas elegidas hoy (sesgo de supervivencia).
Los logs son públicos: acá no se imprime nada de la cartera.
"""
from __future__ import annotations

import numpy as np

from ..nucleo.config import config
from .exposicion import _num
from .semaforo import simbolos

VENTANA = 252        # ruedas para la beta
MIN_RUEDAS = 120     # con menos historia no se calcula
RECIENTE = 20        # ruedas de la comparación con el mercado
CAIDA_SP = 10.0      # el ejemplo que se muestra
VIEJO_MAX = 5        # días de atraso contra SPY que se toleran en el último cierre


def activo() -> bool:
    return str((config().get("beta") or {}).get("modo") or "apagado") == "visible"


def _alinear(px: list, spy: dict) -> tuple[np.ndarray, np.ndarray]:
    """Cierres de los días en que hay dato de los dos."""
    x = [(c, spy[f]) for f, c in px if f in spy and c and c > 0]
    a = np.array(x, dtype=float).reshape(-1, 2)
    return a[:, 0], a[:, 1]


def beta(px: list, spy: dict, ventana: int = VENTANA) -> float | None:
    a, m = _alinear(px, spy)
    a, m = a[-ventana - 1:], m[-ventana - 1:]
    if len(a) < MIN_RUEDAS + 1:
        return None
    ra, rm = np.diff(a) / a[:-1], np.diff(m) / m[:-1]
    v = float(np.var(rm))
    return float(np.mean((ra - ra.mean()) * (rm - rm.mean())) / v) if v > 0 else None


def peor_caida(px: list) -> dict | None:
    """{pct, desde, hasta, anios}: la mayor baja de máximo a mínimo."""
    if len(px) < MIN_RUEDAS:
        return None
    c = np.array([x[1] for x in px], dtype=float)
    d = c / np.maximum.accumulate(c) - 1
    j = int(d.argmin())
    i = int(c[:j + 1].argmax())
    from datetime import date
    dias = (date.fromisoformat(px[-1][0]) - date.fromisoformat(px[0][0])).days
    return {"pct": round(float(d[j]) * 100, 1), "desde": px[i][0], "hasta": px[j][0], "anios": round(dias / 365.25, 1)}


def _reciente(px: list, spy: dict) -> tuple[float, float] | None:
    a, m = _alinear(px, spy)
    if len(a) <= RECIENTE:
        return None
    return (a[-1] / a[-1 - RECIENTE] - 1) * 100, (m[-1] / m[-1 - RECIENTE] - 1) * 100


def valores(cartera: list, precios: dict) -> dict[str, float]:
    """{ticker: valor en pesos}. Una línea en dólares (D o C) se valúa con el precio en pesos del mismo CEDEAR."""
    out: dict[str, float] = {}
    for c in cartera or []:
        tk = str((c or {}).get("ticker") or "").upper()
        base = tk[:-1] if tk[-1:] in ("D", "C") and tk[:-1] in precios else tk
        v = _num((c or {}).get("cantidad")) * _num((precios.get(base) or {}).get("ultimo"))
        if tk and v:
            out[tk] = out.get(tk, 0.0) + v
    return out


def calcular(cartera: list, precios: dict, bajar) -> dict | None:
    """bajar(simbolo) -> [[fecha, cierre], ...] de 5 años. None si no hay CEDEARs o falta SPY."""
    from concurrent.futures import ThreadPoolExecutor
    mios = simbolos(cartera, precios)
    if not mios:
        return None
    sims = list(dict.fromkeys(["SPY", *mios.values()]))
    with ThreadPoolExecutor(6) as ex:
        ser = dict(zip(sims, ex.map(lambda s: bajar(s) or [], sims)))
    if len(ser["SPY"]) <= MIN_RUEDAS:
        return None
    spy, fin = dict(map(tuple, ser["SPY"])), ser["SPY"][-1][0]
    from datetime import date
    viejo = lambda px: (date.fromisoformat(fin) - date.fromisoformat(px[-1][0])).days > VIEJO_MAX
    val = valores(cartera, precios)
    papeles, faltan = {}, []
    for tk, s in mios.items():
        px = ser[s]
        b = beta(px, spy) if px and not viejo(px) else None
        if b is None or not val.get(tk):
            faltan.append(tk)
        if b is not None:
            papeles[tk] = {"beta": round(b, 2), "caida": peor_caida(px), "_r": _reciente(px, spy), "_v": val.get(tk, 0.0)}
    con = [x for x in papeles.values() if x["_v"] > 0]
    total = sum(x["_v"] for x in con)
    out = {"al": fin, "beta": None, "papeles": papeles, "faltan": sorted(faltan), "n": len(con)}
    if total > 0:
        b = sum(x["_v"] * x["beta"] for x in con) / total
        out["beta"] = round(b, 2)
        if all(x["_r"] for x in con):
            mio, sp = (sum(x["_v"] * x["_r"][k] for x in con) / total for k in (0, 1))
            out["reciente"] = {"tuyos": round(mio, 1), "sp": round(sp, 1), "mercado": round(b * sp, 1), "propio": round(mio - b * sp, 1)}
    for x in papeles.values():
        del x["_r"], x["_v"]
    out["linea"] = linea(out)
    return out


def _s(x: float, d: int = 1) -> str:
    return f"{x:+.{d}f}%".replace(".", ",")


def _b(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def linea(r: dict) -> str:
    if r["beta"] is None:
        return ""
    b = r["beta"]
    mov = f"bajar cerca de {abs(b) * CAIDA_SP:.0f}%" if b > 0.05 else "casi no moverse" if b >= -0.05 else f"subir cerca de {-b * CAIDA_SP:.0f}%"
    t = f"📐 Tus CEDEARs tienen beta {_b(b)}: si el S&P 500 cae {CAIDA_SP:.0f}%, tienden a {mov} en dólares (y al revés si sube). Es aproximado: en la historia, 1 de cada 10 carteras cayó unos 6 puntos más de lo esperado."
    q = r.get("reciente")
    if q:
        t += (f" Últimas {RECIENTE} ruedas: tus papeles de hoy {_s(q['tuyos'])}, S&P {_s(q['sp'])}. Por el mercado, {_s(q['mercado'])};"
              f" lo propio de tus papeles, {_s(q['propio'])}.")
    if r["faltan"]:
        t += " Sin contar por falta de datos: " + ", ".join(r["faltan"]) + "."
    return t


def frase(x: dict) -> str:
    c = x.get("caida")
    t = f"beta {_b(x['beta'])}"
    if c:
        f = lambda s: f"{s[5:7]}/{s[:4]}"
        t += f" · peor caída de los últimos {c['anios']:.0f} años: {_s(c['pct'], 0)} ({f(c['desde'])} a {f(c['hasta'])})" if c["anios"] >= 1.5 else \
             f" · peor caída desde que hay datos: {_s(c['pct'], 0)}"
    return t


def agregar(inf: dict, cartera: list, estado: dict, bajar=None) -> dict:
    """Lo que llama la revisión de la mañana. Claves aparte: no toca líneas, texto ni aviso. Si falla, queda como estaba."""
    if not activo():
        return inf
    try:
        if bajar is None:
            from ..datos.gratis import _S, _UA_JSON, _rango_q

            def bajar(s):  # como gratis.yahoo pero sin imprimir el símbolo si falla: el log es público
                from datetime import datetime, timezone
                from urllib.parse import quote
                try:
                    r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?{_rango_q('5y')}&interval=1d",
                               headers=_UA_JSON, timeout=15).json()["chart"]["result"][0]
                    return [[datetime.fromtimestamp(t, timezone.utc).date().isoformat(), c]
                            for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c]
                except Exception:
                    return []
        r = calcular(cartera, estado.get("precios") or {}, bajar)
        if not r:
            return inf
        print(f"[beta] {r['n']} con dato, {len(r['faltan'])} sin dato")
        ps = [{**p, "beta": frase(r["papeles"][p["ticker"]])} if p.get("de") == "cartera" and p.get("ticker") in r["papeles"] else p
              for p in inf.get("papeles") or []]
        return {**inf, "papeles": ps, "beta": {"al": r["al"], "linea": r["linea"]}}
    except Exception as ex:
        print(f"[beta] {type(ex).__name__}")
        return inf
