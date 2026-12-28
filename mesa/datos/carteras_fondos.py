"""Carteras de los fondos comunes argentinos (28/12, pedido de Clau): se guardan una vez por semana para poder ver, con el tiempo, qué
compran y qué venden. SOLO GUARDA E INFORMA: no vota, no propone y ningún analista lo lee.

Fuente: ArgentinaDatos /v1/finanzas/fci/fondos (gratis, una sola consulta, datos de la CNV). Límites de la fuente:
- Muestra las tenencias principales de cada fondo (unas 12) y agrupa lo demás en "resto": que un papel desaparezca de la lista no prueba que lo vendieron.
- No dice la fecha de la cartera (la CNV la publica semanal); `fecha` es la del patrimonio.
- El patrimonio viene en la moneda de cada CLASE (un mismo fondo puede tener clases en pesos y en dólares): se pasa a pesos clase por clase.
- Trae fondos que ya no informan (algunos desde 2020) y alguna cartera con porcentajes absurdos: se descartan.
- Un mismo papel puede llegar con dos nombres ("YPF - D" y "YPF S.A."), según el fondo. Se guarda como viene; para comparar se unen los de ALIAS.
Controlado el 28/12 contra otra base de la CNV (cafci.vercel.app), fondo por fondo.
"""
from __future__ import annotations

import csv
import collections
import gzip
import io
import statistics as st
from datetime import date

URL = "https://api.argentinadatos.com/v1/finanzas/fci/fondos"
CAMPOS = ["codigo_cnv", "fondo", "tipo", "fecha", "patrimonio_pesos", "pct_en_dolares", "activo", "porcentaje"]
DIAS_VIEJO, SUMA_MAX = 30, 200.0  # días sin informar; suma de porcentajes a partir de la cual la cartera es un error
MIN_FONDOS, MIN_CON_CARTERA, MAX_CAIDA = 800, 0.6, 0.15
# los dos nombres con que la fuente trae la misma acción (vistos el 28/12) -> ticker
ALIAS = {n: t for t, ns in {
    "YPFD": ["YPF S.A.", "YPF - D"], "GGAL": ["Grupo Financiero Galicia S.A.", "Grupo Fciero Galicia - B", "Grupo Financiero Galicia - B"],
    "PAMP": ["Pampa Energia S.A.", "Pampa Energia", "Pampa Energía"], "BMA": ["Banco Macro S.A.", "Banco Macro Bansud - B"],
    "BBAR": ["BBVA Argentina S.A.", "BBVA Argentina"], "CEPU": ["Central Puerto S.A.", "Central Puerto"],
    "TGSU2": ["Transportadora Gas del Sur S.A.", "Transp Gas del Sur - B", "Transportadora de Gas del Sur - B"],
    "TGNO4": ["Transportadora de Gas del Norte S.A.", "Transp Gas del Norte C"], "TXAR": ["Ternium Argentina S.A.", "Ternium - A"],
    "BYMA": ["Bolsas y Mercados Argentinos S.A.", "BYMA"], "TRAN": ["Transener S.A.", "Transener - B"],
    "SUPV": ["Grupo Supervielle S.A.", "Grupo Supervielle CB"], "LOMA": ["Loma Negra S.A.", "Loma Negra"],
    "TECO2": ["Telecom Argentina S.A.", "Telecom Argentina - B"]}.items() for n in ns}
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


def filas(j: dict, ccl: float) -> list[dict]:
    """Una fila por fondo y activo. Las clases (A, B, C) de un fondo comparten cartera: se suma su patrimonio en pesos y la cartera va una vez.
    Un fondo sin cartera informada queda con una fila sin activo."""
    clases = [c for c in j.get("fondos") or [] if str(c.get("codigoCNV") or "").strip() and _num(c.get("patrimonio")) is not None and _num(c.get("patrimonio")) >= 0]
    if not clases:
        return []
    ultimo = max(str(c.get("fecha") or "")[:10] for c in clases)
    fondos: dict[str, list[dict]] = {}
    for c in clases:
        try:
            viejo = (date.fromisoformat(ultimo) - date.fromisoformat(str(c.get("fecha") or "")[:10])).days > DIAS_VIEJO
        except ValueError:
            viejo = True
        if not viejo:
            fondos.setdefault(str(c["codigoCNV"]).strip(), []).append(c)
    out = []
    for cod in sorted(fondos):
        cs = fondos[cod]
        usd = sum(_num(c["patrimonio"]) * ccl for c in cs if es_dolar(c.get("moneda")))
        tot = usd + sum(_num(c["patrimonio"]) for c in cs if not es_dolar(c.get("moneda")))
        base = {"codigo_cnv": cod, "fondo": str(cs[0].get("nombre") or "").split(" - Clase")[0].strip(), "tipo": cs[0].get("tipoRenta") or "",
                "fecha": max(str(c["fecha"])[:10] for c in cs), "patrimonio_pesos": round(tot, 2), "pct_en_dolares": round(100 * usd / tot, 1) if tot else 0.0}
        for a, p in sorted(_cartera(cs).items(), key=lambda x: (-x[1], x[0])) or [("", None)]:
            out.append(base | {"activo": a, "porcentaje": None if p is None else round(p, 4)})
    return out


def _cartera(clases: list[dict]) -> dict[str, float]:
    """La fuente no fecha la cartera y a veces las clases traen dos versiones: va la que más se repite (si empatan, la de las clases con más plata)."""
    votos: dict[tuple, list[float]] = collections.defaultdict(lambda: [0, 0.0])
    for c in clases:
        car: dict[str, float] = {}
        for a in c.get("composicionCartera") or []:
            n, p = " ".join(str(a.get("nombre") or "").split()), _num(a.get("porcentaje"))
            if n and p is not None:
                car[n] = car.get(n, 0.0) + p
        if car and sum(abs(p) for p in car.values()) <= SUMA_MAX:
            v = votos[tuple(sorted(car.items()))]
            v[0] += 1
            v[1] += _num(c["patrimonio"])
    return dict(max(votos.items(), key=lambda x: (x[1], x[0]))[0]) if votos else {}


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
        out.append(f | {"patrimonio_pesos": float(f["patrimonio_pesos"]), "pct_en_dolares": float(f["pct_en_dolares"]), "porcentaje": _num(f["porcentaje"])})
    return out


def _tenencias(fs: list[dict]) -> dict[tuple[str, str], float]:
    """(fondo, activo) -> millones de pesos. "Resto de Activos" no es un papel."""
    out: dict[tuple[str, str], float] = collections.defaultdict(float)
    for f in fs:
        if f["activo"] and f["porcentaje"] and not f["activo"].lower().startswith("resto de"):
            out[(f["codigo_cnv"], ALIAS.get(f["activo"], f["activo"]))] += f["patrimonio_pesos"] * f["porcentaje"] / 100 / 1e6
    return dict(out)


def comparar(antes: list[dict], despues: list[dict]) -> dict:
    """Compras y ventas ESTIMADAS por activo, en millones de pesos de hoy. El movimiento del precio sale de los propios fondos: es la variación
    mediana entre los que lo tienen las dos veces (la mayoría no opera en una semana). Los que recién aparecen o desaparecen se cuentan aparte."""
    A, D = _tenencias(antes), _tenencias(despues)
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
