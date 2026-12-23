"""Ganancia por acción de los últimos 12 meses, bien sumada (23/12/2026).

Antes se sumaban los últimos 4 trimestres publicados. Pero casi ninguna empresa publica el cuarto trimestre por separado
(solo el año entero), así que se salteaba y entraba en su lugar uno de más de un año. En 76 de 181 empresas daba más de 10%
de diferencia (Costco: 19,67 en vez de 21,92). Ahora: año anterior + lo que va de este año - lo mismo del año anterior.
"""
from __future__ import annotations

from datetime import date, timedelta

from .trampa import GANANCIA, _dias, _hace, _serie, doce_meses

EPS = ("EarningsPerShareDiluted", "EarningsPerShareBasic")
ACCIONES = "WeightedAverageNumberOfDilutedSharesOutstanding"
VIEJO = 250  # días desde el cierre: el balance anual tarda hasta 3 meses y el trimestre siguiente todavía no salió
CLAVES = EPS + GANANCIA + (ACCIONES,)


def _u(g: dict, k: str, un: str) -> list[dict]:
    return ((g.get(k) or {}).get("units") or {}).get(un) or []


def _trimestres_seguidos(xs: list[dict], hasta: str) -> dict[str, float]:
    """Suma de 4 trimestres SOLO si son seguidos (para las que sí publican los cuatro)."""
    q: dict[str, tuple[str, float]] = {}
    for x in xs:
        if x.get("start") and x.get("end") and x.get("filed") and x["filed"] <= hasta and 80 <= _dias(x["start"], x["end"]) <= 100:
            q[x["end"]] = min(q.get(x["end"], (x["filed"], x["val"])), (x["filed"], x["val"]))
    f = sorted(q)
    return {f[i]: sum(q[e][1] for e in f[i - 3:i + 1]) for i in range(3, len(f)) if 255 <= _dias(f[i - 3], f[i]) <= 290}


def _acciones(g: dict, fin: str, hasta: str) -> float | None:
    """Acciones promedio del período más corto que cierra en `fin`, como se publicaron la primera vez."""
    xs = [x for x in _u(g, ACCIONES, "shares") if x.get("start") and x.get("filed") and x["filed"] <= hasta
          and abs(_dias(x["end"], fin)) <= 10 and x.get("val")]
    return min(xs, key=lambda x: (x["filed"], _dias(x["start"], x["end"])))["val"] if xs else None


def calcular(g: dict, hasta: str = "9999") -> dict | None:
    """{eps, al, crec, desdobla} con lo publicado hasta `hasta`. `g` = facts["us-gaap"] de la SEC."""
    xs = _u(g, EPS[0], "USD/shares") or _u(g, EPS[1], "USD/shares")
    e = {**_trimestres_seguidos(xs, hasta), **doce_meses(xs, hasta)}
    gan = _serie(g, GANANCIA, hasta)
    if not e and not gan:
        return None
    fin = max(e) if e else ""
    if gan and max(gan) > fin:  # la ganancia por acción quedó vieja (HAL: 2019): ganancia total sobre acciones
        z = max(gan)
        n = _acciones(g, z, hasta)
        if n and n >= 1e6:  # menos que eso es un error de unidades de la empresa (miles por unidades)
            g1 = _hace(gan, z, 1)
            e, fin = {**e, z: gan[z] / n}, z
            if g1 is not None:
                e[(date.fromisoformat(z) - timedelta(days=365)).isoformat()] = g1 / n
    tope = hasta if hasta < "9999" else date.today().isoformat()
    if not e or _dias(fin, tope) > VIEJO:  # mejor sin dato que con uno de hace años
        return None
    eps, ant = e[fin], _hace(e, fin, 1)
    n0 = _acciones(g, fin, hasta)
    n1 = _acciones(g, (date.fromisoformat(fin) - timedelta(days=365)).isoformat(), hasta)
    # desdoblamiento (o agrupamiento) en el año: los datos viejos están en acciones de antes y no se pueden mezclar
    desdobla = bool(n0 and n1 and not 0.7 < n0 / n1 < 1.4 and gan.get(fin) is not None)
    if desdobla:
        g1 = _hace(gan, fin, 1)
        eps, ant = gan[fin] / n0, (g1 / n0 if g1 is not None else None)
    pub = min((x["filed"] for k in EPS + GANANCIA for un in ("USD/shares", "USD") for x in _u(g, k, un)
               if x.get("end") == fin and x.get("filed") and x["filed"] <= hasta), default=fin)
    return {"eps": round(eps, 4), "al": fin, "pub": pub, "desdobla": desdobla,
            "crec": round(eps / ant - 1, 4) if ant and ant > 0 and eps > 0 else None}
