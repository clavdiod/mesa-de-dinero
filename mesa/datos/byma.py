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


def en_escala(filas: list[dict], velas: list[dict], cercanas: int = 7) -> dict[str, dict]:
    """{fecha: vela} con las filas de BYMA llevadas a la escala de lo guardado (dividendos, cambios de ratio), comparando
    apertura, máximo, mínimo y cierre de las ruedas sanas (con volumen) más cercanas (solo la apertura fallaba en COST). Si no hay 3 para comparar, no son parejas, o la
    escala cambia justo ahí (corte de dividendo entre las de antes y las de después: COST 24/11), esa fecha no va."""
    import statistics as st
    campos = ("apertura", "maximo", "minimo", "cierre")
    sanas = {v["fecha"]: v for v in velas if v.get("volumen") and all(v.get(c) for c in campos)}
    rel = {f["fecha"]: [sanas[f["fecha"]][c] / f[c] for c in campos] for f in filas if f["fecha"] in sanas and all(f.get(c) for c in campos)}
    out = {}
    for f in filas:
        d = date.fromisoformat(f["fecha"])
        cerca = [rel[x] for x in sorted(rel, key=lambda x: abs((date.fromisoformat(x) - d).days))[:cercanas]]
        if len(cerca) < 3:
            continue
        antes = [y for x in sorted(x for x in rel if x < f["fecha"])[-4:] for y in rel[x]]
        despues = [y for x in sorted(x for x in rel if x > f["fecha"])[:4] for y in rel[x]]
        if f["fecha"] not in rel and len(antes) >= 12 and len(despues) >= 12 and abs(st.median(antes) / st.median(despues) - 1) > 0.005:
            continue
        cerca = [x for r in cerca for x in r]
        k = st.median(cerca)
        if st.median(abs(x / k - 1) for x in cerca) > 0.01:
            continue
        k = 1.0 if abs(k - 1) < 0.0005 else k
        out[f["fecha"]] = {**f, **{c: round(f[c] * k, 4) for c in campos}}
    return out
