"""Despegue sin volumen (1/1/2027, pedido de Clau: buscar en la historia qué predice subas y caídas). MODO INFORMA: no vota, no frena, no cambia cantidades, alarmas ni ventas.

Una acción argentina que en 5 ruedas subió 8% o más que el grupo (las 30 más operadas), con el volumen de la semana igual o menor al normal, después
se queda atrás. Con la historia (rama claude/prueba-volumen-corto, scripts/probar_goma.py), a 10 ruedas, contra el grupo y sin comisión: -1,2 puntos hasta 2018
(691 casos) y -1,9 en 2019-2026 (470); rinde menos que el grupo 62 de cada 100 veces (un papel cualquiera, 54). A 20 ruedas, -1,5 y -2,8.
Límites: se queda atrás, no es una caída segura; en las 10 más operadas es más débil; no alcanza para vender y recomprar. Por eso va solo en compras propuestas.
Afuera (rama claude/prueba-predecir-2), a 10 ruedas, hasta 2018 y desde 2019: Brasil -1,1 y -0,1; México 0,0 y -0,5; Chile -0,5 y -1,3. Mismo sentido, sin confirmarse.

Sin IA ni IOL: velas gratis de Yahoo, una vez por día y solo si hay una compra argentina propuesta. Usa ruedas anteriores a hoy, igual que la prueba.
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from statistics import mean, median

GRUPO, OPERO, MIN_GRUPO, UMBRAL, MAX_DIAS, CLAVE = 30, 55, 15, 8.0, 6, "macro/despegue"


def calcular(velas: dict[str, list[dict]], hoy: str) -> dict | None:
    """{'fecha', 'fecha_dato', 'papeles': {ticker: {'despegue_pct', 'volumen_veces', 'senal'}}}. None si los datos están viejos o hay pocos papeles."""
    dat = {t: {x["fecha"]: x for x in v if x.get("c") and x["c"] > 0 and x["fecha"] < hoy} for t, v in velas.items()}
    cuantos: dict[str, int] = {}
    for d in dat.values():
        for f, x in d.items():
            cuantos[f] = cuantos.get(f, 0) + ((x.get("v") or 0) > 0)
    fs = sorted(f for f, n in cuantos.items() if n >= 8)[-75:]
    if len(fs) < 70 or (date.fromisoformat(hoy) - date.fromisoformat(fs[-1])).days > MAX_DIAS:
        return None
    N, cie, mon = len(fs), {}, {}
    for t, d in dat.items():
        c, ult = [], None
        for f in fs:
            ult = d[f]["c"] if f in d else ult
            c.append(ult)
        cie[t], mon[t] = c, [(d[f]["c"] * (d[f].get("v") or 0) if f in d else 0) for f in fs]

    def en_grupo(i: int) -> list[str]:
        ap = [(median(mon[t][i - 60:i]), t) for t in dat if cie[t][i - 1] and sum(m > 0 for m in mon[t][i - 60:i]) >= OPERO]
        return [t for _, t in sorted(ap, reverse=True)[:GRUPO]]

    var = lambda t, i: math.log(cie[t][i] / cie[t][i - 1])
    rel: dict[str, float] = {}
    hoy_g = en_grupo(N - 1)
    if len(hoy_g) < MIN_GRUPO:
        return None
    for i in range(N - 5, N):
        g = mean(max(-.3, min(.3, var(t, i))) for t in en_grupo(i))
        for t in hoy_g:
            e = var(t, i) - g
            if abs(e) > .45:  # división mal cargada: ese papel no se informa
                rel[t] = float("nan")
            else:
                rel[t] = rel.get(t, 0.0) + max(-.35, min(.35, e))
    out = {}
    for t in hoy_g:
        sem, nor = [math.log(m) for m in mon[t][N - 5:] if m > 0], [math.log(m) for m in mon[t][N - 65:N - 5] if m > 0]
        if math.isnan(rel[t]) or len(sem) < 4 or len(nor) < 45:
            continue
        d, v = (math.exp(rel[t]) - 1) * 100, math.exp(mean(sem) - mean(nor))
        out[t] = {"despegue_pct": round(d, 1), "volumen_veces": round(v, 2), "senal": d >= UMBRAL and v <= 1}
    return {"fecha": hoy, "fecha_dato": fs[-1], "papeles": out}


def del_dia(almacen, hoy: str, tickers=None, velas=None) -> dict | None:
    g = almacen.get(CLAVE) or {}
    if g.get("fecha") == hoy:
        return g
    from ..datos import gratis
    if tickers is None:
        tk = {str(x["simbolo"]).upper() for x in gratis.data912("acciones")}
        tickers = sorted(t for t in tk if not (t[-1] in "DCB" and t[:-1] in tk) and not t.endswith((".D", ".C")))
    velas = velas or (lambda t: gratis.yahoo_ohlcv(t + ".BA", "6mo"))
    with ThreadPoolExecutor(8) as ex:
        x = calcular(dict(zip(tickers, ex.map(velas, tickers))), hoy)
    if x:
        almacen.put(CLAVE, x)
    return x


def texto(d: dict) -> str:
    n = lambda x, k: f"{x:.{k}f}".replace(".", ",")
    return (f"Subió {n(d['despegue_pct'], 1)}% más que el resto en 5 ruedas y con poco volumen ({n(d['volumen_veces'], 1)} veces lo normal). Así, 62 de cada 100 veces rindió menos "
            "que las demás en las 2 semanas siguientes (un papel cualquiera, 54). Conviene esperar de 10 a 20 ruedas para comprarla. No es motivo para vender si ya la tenés.")


def anotar_todas(nuevas: list[dict], es_argentina, dame) -> list[dict]:
    """Agrega p['despegue'] solo a la compra argentina que cumple la señal. No toca nada más."""
    cual = [bool(es_argentina(str(p.get("ticker") or "").upper())) for p in nuevas]
    pa = ((dame() or {}).get("papeles") or {}) if any(cual) else {}
    out = []
    for p, k in zip(nuevas, cual):
        d = pa.get(str(p.get("ticker") or "").upper()) if k else None
        out.append({**p, "despegue": {"texto": texto(d), "despegue_pct": d["despegue_pct"], "volumen_veces": d["volumen_veces"]}} if d and d["senal"] else p)
    return out
