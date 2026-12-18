"""Dólar MEP más barato (18/12/2026, pedido de Clau).

Para comprar dólares MEP se compra un papel en pesos y se vende el mismo papel en dólares (línea "D").
Cada papel deja un dólar distinto: precio en pesos / precio en dólares. Acá se arma el ranking de la
opción más barata a la más cara, con las puntas reales (se compra a la punta vendedora en pesos y se
vende a la punta compradora en dólares) y la comisión de las dos puntas.

Fuentes: paneles de IOL (soberanos, CEDEARs) y data912 (bonos, ONs, CEDEARs), sin gastar cupo de IOL.
Las ONs tienen la línea en pesos con "O" al final (YMCXO) y la de dólares con "D" (YMCXD).
"""
from __future__ import annotations

import math
import statistics as st

from ..nucleo.config import config

TIPOS = ("bono", "on", "cedear")


def _cfg() -> dict:
    c = config()
    d = c.get("dolar_mep") or {}
    ida_vuelta = float((c.get("capital") or {}).get("comision_ida_vuelta_pct", 1.2))
    return {"comision_pct": float(d.get("comision_por_punta_pct", ida_vuelta / 2)),
            "top": int(d.get("top", 8)),
            "ejemplo_ars": float(d.get("ejemplo_ars", 1_000_000)),
            "desvio_max_pct": float(d.get("desvio_max_pct", 6.0)),
            "monto_min_usd": float(d.get("monto_min_usd", 5_000))}


def _juntar(fuentes: list[tuple[str, list[dict]]]) -> dict[str, dict]:
    """Un título por símbolo. Si dos fuentes lo traen, queda el que tiene las dos puntas."""
    out: dict[str, dict] = {}
    for tipo, titulos in fuentes:
        for t in titulos or []:
            s = str(t.get("simbolo") or "").upper()
            if not s or not (t.get("ultimo") or t.get("compra") or t.get("venta")):
                continue
            ya = out.get(s)
            tiene = bool(t.get("compra") and t.get("venta"))
            if ya is None or (tiene and not (ya.get("compra") and ya.get("venta"))):
                out[s] = {**t, "tipo": tipo}
    return out


def _pares(titulos: dict[str, dict]) -> list[tuple[str, str, str]]:
    """(línea en pesos, línea en dólares MEP, tipo)."""
    out = []
    for s, t in titulos.items():
        tipo = t["tipo"]
        if tipo == "on":
            if s.endswith("O") and (s[:-1] + "D") in titulos:
                out.append((s, s[:-1] + "D", tipo))
        elif not s.endswith(("D", "C")) or s[:-1] not in titulos:  # AAPLD/AL30C son líneas en dólares, no papeles
            if (s + "D") in titulos:
                out.append((s, s + "D", tipo))
    return out


def _f(x) -> float | None:
    try:
        v = float(x)
        return v if v > 0 and math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def calcular(fuentes: list[tuple[str, list[dict]]], mep_ref: float | None = None, cfg: dict | None = None) -> dict:
    """Ranking del dólar MEP por papel. `fuentes` = [(tipo, títulos normalizados)], tipo en bono/on/cedear."""
    cfg = {**_cfg(), **(cfg or {})}
    c = cfg["comision_pct"] / 100
    titulos = _juntar(fuentes)
    filas = []
    for s_ars, s_usd, tipo in _pares(titulos):
        a, u = titulos[s_ars], titulos[s_usd]
        venta_ars, compra_usd = _f(a.get("venta")), _f(u.get("compra"))
        con_puntas = bool(venta_ars and compra_usd)
        if not con_puntas:
            # sin puntas solo vale si las dos líneas operaron hoy (si no, el último precio es viejo)
            if not ((a.get("volumen") or 0) > 0 and (u.get("volumen") or 0) > 0):
                continue
            venta_ars, compra_usd = _f(a.get("ultimo")), _f(u.get("ultimo"))
            if not (venta_ars and compra_usd):
                continue
        factor = 100.0 if tipo in ("bono", "on") else 1.0  # bonos y ONs cotizan cada 100 nominales
        monto_usd = (u.get("volumen") or 0) * (_f(u.get("ultimo")) or compra_usd) / factor
        if monto_usd < cfg["monto_min_usd"]:
            continue  # casi no opera en dólares: la punta compradora no es confiable
        tc = venta_ars / compra_usd
        tc_neto = venta_ars * (1 + c) / (compra_usd * (1 - c))
        q = _f(u.get("cantidad_compra"))
        filas.append({"ticker": s_ars, "ticker_usd": s_usd, "tipo": tipo,
                      "precio_ars": round(venta_ars, 4), "precio_usd": round(compra_usd, 4),
                      "tc": round(tc, 2), "tc_neto": round(tc_neto, 2), "con_puntas": con_puntas,
                      "monto_usd": round(monto_usd), "factor": factor,
                      "punta_usd": round(q * compra_usd / factor) if q else None,
                      "spread_ars_pct": round((a["venta"] / a["compra"] - 1) * 100, 2)
                      if _f(a.get("venta")) and _f(a.get("compra")) else None})
    if not filas:
        return {"filas": [], "comision_pct": cfg["comision_pct"], "ejemplo_ars": cfg["ejemplo_ars"], "descartados": 0}
    # un dólar implícito muy lejos del resto es un precio viejo o una punta suelta, no una oportunidad
    med = st.median(f["tc"] for f in filas)
    buenos = [f for f in filas if abs((f["tc"] / med - 1) * 100) <= cfg["desvio_max_pct"]]
    top = sorted(buenos, key=lambda f: f["tc_neto"])[: cfg["top"]]
    base = top[0]["tc_neto"] if top else None
    monto = cfg["ejemplo_ars"]
    for i, f in enumerate(top, 1):
        f["puesto"] = i
        f["vs_mejor_pct"] = round((f["tc_neto"] / base - 1) * 100, 2)
        f["ejemplo"] = ejemplo(f, monto, cfg["comision_pct"])
    return {"filas": top, "candidatos": len(buenos), "descartados": len(filas) - len(buenos),
            "mediana": round(med, 2), "mep_al30": mep_ref, "comision_pct": cfg["comision_pct"], "ejemplo_ars": monto,
            "texto": resumen(top, monto)}


def ejemplo(f: dict, monto_ars: float, comision_pct: float) -> dict:
    """Con `monto_ars` pesos: cuántos nominales se compran, cuánto se gasta y cuántos dólares quedan."""
    c = comision_pct / 100
    p_ars, p_usd = f["precio_ars"] / f["factor"], f["precio_usd"] / f["factor"]
    nominales = int(monto_ars // (p_ars * (1 + c)))  # nominales enteros (lámina mínima 1)
    gasto = nominales * p_ars * (1 + c)
    usd = nominales * p_usd * (1 - c)
    # "dolares" = lo que te deja el monto entero a ese dólar: así la columna sigue el mismo orden que el precio.
    # Con nominales enteros sobra algo de plata (en CEDEARs caros, bastante): eso va en el paso a paso.
    return {"dolares": round(monto_ars / f["tc_neto"], 2), "nominales": nominales, "pesos": round(gasto, 2),
            "dolares_enteros": round(usd, 2), "sobra_ars": round(monto_ars - gasto, 2)}


def _ar(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def resumen(top: list[dict], monto: float) -> str:
    if not top:
        return "Sin papeles con las dos líneas operando para calcular el dólar MEP."
    m, p = top[0], top[-1]
    txt = (f"El dólar MEP más barato sale con {m['ticker']} a ${_ar(m['tc_neto'])} (con comisiones): comprás {m['ticker']} en pesos "
           f"y vendés {m['ticker_usd']} en dólares. Con ${_ar(monto, 0)} te quedan US$ {_ar(m['ejemplo']['dolares'])}.")
    if len(top) > 1:
        txt += (f" El más caro del top, {p['ticker']}, sale ${_ar(p['tc_neto'])} ({_ar(p['vs_mejor_pct'])}% más): "
                f"US$ {_ar(p['ejemplo']['dolares'])} con la misma plata.")
    return txt
