"""Ficha técnica gratis de BYMA (open.bymadata): fecha de emisión, vencimiento y tasa de las LECAP y BONCAP.

Con eso se calcula lo que pagan al final, cada 100 nominales: VF = 100 × (1 + TEM) ^ (meses entre emisión y vencimiento),
contando los meses como 30/360 (verificado con IOL: S13N6 109,65; S29E7 111,68; T30A7 157,34).
"""
from __future__ import annotations

import re
from datetime import date

_B = "https://open.bymadata.com.ar/vanoms-be-core/rest/api/bymadata/free/"
_H = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Accept": "application/json",
      "Origin": "https://open.bymadata.com.ar", "Referer": "https://open.bymadata.com.ar/"}
LETRA = re.compile(r"^[ST]\d{2}[A-Z]\d$")


def ficha(tk: str) -> dict | None:
    from .gratis import _S
    try:
        r = _S.post(_B + "bnown/fichatecnica/especies/general", json={"symbol": tk, "Content-Type": "application/json"},
                    headers=_H, timeout=30, verify=False)
        d = (r.json().get("data") or [None])[0]
    except Exception as ex:
        print(f"[byma] {tk}: {ex}")
        return None
    return d


def meses_30_360(desde: date, hasta: date) -> float:
    d1, d2 = min(desde.day, 30), (min(hasta.day, 30) if desde.day >= 30 or hasta.day < 31 else hasta.day)
    return ((hasta.year - desde.year) * 360 + (hasta.month - desde.month) * 30 + (d2 - d1)) / 30


def tem_de(texto: str) -> float | None:
    m = re.search(r"(?:mensual|TEM)[^0-9]{0,40}(\d+[.,]\d+)\s*%", texto or "", re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def letra(tk: str) -> dict | None:
    """{vence, valor_final, tipo, tem, emision} o None si BYMA no trae la tasa."""
    d = ficha(tk)
    if not d or not d.get("fechaEmision") or not d.get("fechaVencimiento"):
        return None
    em, vt = date.fromisoformat(d["fechaEmision"][:10]), date.fromisoformat(d["fechaVencimiento"][:10])
    tem = tem_de(d.get("interes") or "")
    tipo = "BONCAP" if "BONO" in (d.get("denominacion") or "").upper() else "LECAP"
    out = {"vence": vt.isoformat(), "emision": em.isoformat(), "tipo": tipo, "tem_emision": tem, "fuente": "BYMA"}
    if tem:
        out["valor_final"] = round(100 * (1 + tem / 100) ** meses_30_360(em, vt), 6)
    return out


def historial(tk: str, desde: date, hasta: date) -> list[dict]:
    """26/12: velas diarias oficiales y gratis (open.bymadata, plazo 24 hs). Trae todos los CEDEARs, también los ~200 que data912
    no tiene (IOL por API no da historia de CEDEARs). Vienen ajustadas por dividendos: usar en_escala() antes de mezclar."""
    from datetime import datetime, time, timedelta, timezone
    from .gratis import _S
    ar = timezone(timedelta(hours=-3))
    try:
        r = _S.get(_B + "chart/historical-series/history", headers=_H, timeout=20, verify=False, params={
            "symbol": f"{tk} 24HS", "resolution": "D", "from": int(datetime.combine(desde, time(0), ar).timestamp()),
            "to": int(datetime.combine(hasta, time(23, 59), ar).timestamp())})
        r.raise_for_status()
        d = r.json()
        out = [{"fecha": datetime.fromtimestamp(t, ar).date().isoformat(), "apertura": float(o), "maximo": float(h), "minimo": float(l),
                "cierre": float(c), "volumen": float(v or 0)}
               for t, o, h, l, c, v in zip(d["t"], d["o"], d["h"], d["l"], d["c"], d["v"]) if c]
    except Exception as ex:
        print(f"[byma] historial {tk}: {type(ex).__name__}")
        return []
    return [v for v in out if desde.isoformat() <= v["fecha"] <= hasta.isoformat()]


def _factor(guardada: dict, fila: dict) -> float | None:
    """guardado / BYMA de una rueda. El ajuste por dividendo es el mismo número en las cuatro puntas de la vela; la foto de las
    17:10 puede diferir en alguna, así que vale el que se repite en dos o más. Si ninguno se repite, None."""
    r = [guardada[c] / fila[c] for c in ("apertura", "maximo", "minimo", "cierre") if guardada.get(c) and fila.get(c)]
    iguales = max(([y for y in r if abs(y / x - 1) <= 0.0003] for x in r), key=len, default=[])
    return sum(iguales) / len(iguales) if len(iguales) >= 2 else None


def en_escala(filas: list[dict], velas: list[dict]) -> dict[str, dict]:
    """{fecha: vela} con las filas de BYMA llevadas a la escala de lo guardado (dividendos, cambios de ratio).
    28/12: el factor sale de la rueda sana más cercana de cada lado. Si las dos coinciden, no hay nada que adivinar (así se
    completan los ETFs que cortaron dividendo días antes: ACWI, FXI, EWY). Si difieren más de 0,5%, el corte cae justo en el hueco
    (COST 24/11, GDX 21/12) y esa fecha no va. Tampoco va si falta un lado o hay menos de 3 ruedas para comparar."""
    sanas = {v["fecha"]: v for v in velas if v.get("volumen")}
    k = {f["fecha"]: x for f in filas if f["fecha"] in sanas and (x := _factor(sanas[f["fecha"]], f))}
    if len(k) < 3:
        return {}
    out = {}
    for f in filas:
        d = f["fecha"]
        antes, despues = max((x for x in k if x < d), default=None), min((x for x in k if x > d), default=None)
        if d in k:
            m = k[d]
        elif antes and despues and abs(k[antes] / k[despues] - 1) <= 0.005:
            m = k[antes]
        else:
            continue
        m = 1.0 if abs(m - 1) < 0.0005 else m
        out[d] = {**f, **{c: round(f[c] * m, 4) for c in ("apertura", "maximo", "minimo", "cierre")}}
    return out
