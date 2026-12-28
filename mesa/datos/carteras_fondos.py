"""Carteras de los fondos comunes argentinos (28/12, pedido de Clau): se guardan una vez por semana para poder ver, con el tiempo, qué
compran y qué venden. SOLO GUARDA E INFORMA: no vota, no propone y ningún analista lo lee.

Fuente: ArgentinaDatos /v1/finanzas/fci/fondos (gratis, una sola consulta, datos de la CNV). Límites de la fuente:
- Muestra las tenencias principales de cada fondo (unas 12) y agrupa lo demás en "resto": que un papel desaparezca de la lista no prueba que lo vendieron.
- No dice la fecha de la cartera (la CNV la publica semanal); `fecha` es la del patrimonio.
- El patrimonio viene en la moneda del fondo: los que son en dólares se pasan a pesos acá (sumarlos directo fue el error del 28/12).
"""
from __future__ import annotations

import csv
import gzip
import io
import statistics as st

URL = "https://api.argentinadatos.com/v1/finanzas/fci/fondos"
CAMPOS = ["codigo_cnv", "fondo", "tipo", "moneda", "fecha", "patrimonio", "activo", "porcentaje"]
MIN_FONDOS, MIN_CON_CARTERA, MAX_CAIDA = 800, 0.6, 0.15
MIN_EN_COMUN = 5  # fondos que tienen el papel las dos veces, para estimar cuánto se movió su precio


class DatosIncompletos(Exception):
    """La fuente contestó algo que no conviene guardar."""


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def es_dolar(moneda) -> bool:
    m = str(moneda or "").lower()
    return "dolar" in m.replace("ó", "o") or m.startswith("us")


def filas(j: dict) -> list[dict]:
    """Una fila por fondo y activo. Las clases (A, B, C) de un fondo comparten cartera: se suma su patrimonio y la cartera va una sola vez.
    Un fondo sin cartera informada queda con una fila sin activo."""
    fondos: dict[str, dict] = {}
    for c in j.get("fondos") or []:
        cod, pat = str(c.get("codigoCNV") or c.get("fondoId") or "").strip(), _num(c.get("patrimonio"))
        if not cod or pat is None or pat < 0:
            continue
        f = fondos.setdefault(cod, {"codigo_cnv": cod, "fondo": str(c.get("nombre") or "").split(" - Clase")[0].strip(), "tipo": c.get("tipoRenta") or "",
                                    "moneda": c.get("moneda") or "", "fecha": "", "patrimonio": 0.0, "cartera": {}, "_f": ""})
        fe = str(c.get("fecha") or "")[:10]
        f["patrimonio"] += pat
        f["fecha"] = max(f["fecha"], fe)
        car: dict[str, float] = {}
        for a in c.get("composicionCartera") or []:
            n, p = " ".join(str(a.get("nombre") or "").split()), _num(a.get("porcentaje"))
            if n and p is not None:
                car[n] = car.get(n, 0.0) + p
        if car and fe >= f["_f"]:  # la de la clase con dato más nuevo
            f["cartera"], f["_f"] = car, fe
    out = []
    for cod in sorted(fondos):
        f = fondos[cod]
        base = {k: f[k] for k in CAMPOS[:5]} | {"patrimonio": round(f["patrimonio"], 2)}
        for a, p in sorted(f["cartera"].items(), key=lambda x: (-x[1], x[0])) or [("", None)]:
            out.append(base | {"activo": a, "porcentaje": None if p is None else round(p, 4)})
    return out


def cuenta(fs: list[dict]) -> dict:
    todos, con = {f["codigo_cnv"] for f in fs}, {f["codigo_cnv"] for f in fs if f["activo"]}
    return {"fondos": len(todos), "con_cartera": len(con), "activos": len({f["activo"] for f in fs if f["activo"]})}


def controlar(fs: list[dict], anterior: list[dict] | None = None) -> dict:
    """Mejor un hueco avisado que una foto mala guardada para siempre."""
    c = cuenta(fs)
    if c["fondos"] < MIN_FONDOS:
        raise DatosIncompletos(f"solo {c['fondos']} fondos (se esperan {MIN_FONDOS} o más)")
    if c["con_cartera"] < MIN_CON_CARTERA * c["fondos"]:
        raise DatosIncompletos(f"solo {c['con_cartera']} de {c['fondos']} fondos traen cartera")
    if anterior:
        a = cuenta(anterior)
        for k in ("fondos", "con_cartera"):
            if c[k] < (1 - MAX_CAIDA) * a[k]:
                raise DatosIncompletos(f"{k}: {c[k]}, contra {a[k]} de la vez anterior")
    return c


def a_bytes(fs: list[dict]) -> bytes:
    s = io.StringIO()
    w = csv.DictWriter(s, CAMPOS, lineterminator="\n")
    w.writeheader()
    w.writerows(fs)
    return gzip.compress(s.getvalue().encode("utf-8"), mtime=0)  # mtime=0: los mismos datos dan el mismo archivo


def de_bytes(b: bytes) -> list[dict]:
    out = []
    for f in csv.DictReader(io.StringIO(gzip.decompress(b).decode("utf-8"))):
        out.append(f | {"patrimonio": float(f["patrimonio"]), "porcentaje": _num(f["porcentaje"])})
    return out


def _tenencias(fs: list[dict], ccl: float) -> dict[tuple[str, str], float]:
    """(fondo, activo) -> millones de pesos."""
    return {(f["codigo_cnv"], f["activo"]): f["patrimonio"] * (ccl if es_dolar(f["moneda"]) else 1) * f["porcentaje"] / 100 / 1e6
            for f in fs if f["activo"] and f["porcentaje"]}


def comparar(antes: list[dict], despues: list[dict], ccl_antes: float, ccl_despues: float) -> dict:
    """Compras y ventas ESTIMADAS por activo, en millones de pesos de hoy. El movimiento del precio sale de los propios fondos: es la variación
    mediana entre los que lo tienen las dos veces (la mayoría no opera en una semana). Los que recién aparecen o desaparecen se cuentan aparte."""
    A, D = _tenencias(antes, ccl_antes), _tenencias(despues, ccl_despues)
    siguen = {f["codigo_cnv"] for f in antes if f["activo"]} & {f["codigo_cnv"] for f in despues if f["activo"]}
    por: dict[str, dict] = {}
    for k in set(A) | set(D):
        if k[0] in siguen:
            por.setdefault(k[1], {})[k[0]] = (A.get(k), D.get(k))
    out = []
    for activo, x in por.items():
        r = [d / a for a, d in x.values() if a and d]
        if len(r) < MIN_EN_COMUN:
            continue
        p = st.median(r)
        out.append({"activo": activo, "neto": round(sum(d - a * p for a, d in x.values() if a and d), 1), "tenencia": round(sum(d or 0 for _, d in x.values()), 1),
                    "en_comun": len(r), "aparecen": sum(1 for a, d in x.values() if d and not a), "desaparecen": sum(1 for a, d in x.values() if a and not d)})
    ca, cd = _carteras(antes), _carteras(despues)
    iguales = sum(1 for c in siguen if ca[c] == cd[c])
    return {"activos": sorted(out, key=lambda x: -x["neto"]), "fondos": len(siguen), "sin_cambios": iguales}


def _carteras(fs: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in fs:
        if f["activo"]:
            out.setdefault(f["codigo_cnv"], {})[f["activo"]] = f["porcentaje"]
    return out
