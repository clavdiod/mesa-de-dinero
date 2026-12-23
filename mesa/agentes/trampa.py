"""Chequeo de trampa de valor (23/12/2026, pedido de Clau a partir de la guía de Finance Nerd): ¿la ganancia de los últimos
12 meses se puede sostener? Tres señales con los balances de la SEC, sin consultas nuevas y sin IOL:

  1. salto: la ganancia es el doble o más que el promedio de los 4 años anteriores (Moderna 2021).
  2. ventas en baja: vendió menos que en los 12 meses anteriores.
  3. por única vez: la ganancia final supera a la del negocio (operativa): hubo algo de afuera (venta de activos, impuestos).

SOLO INFORMA: no vota, no frena ni propone compras. Usa la ganancia total de la empresa (no por acción) para que los
desdoblamientos no rompan la comparación.

Probado (23/12, scripts/probar_trampa.py): 8.063 balances de 179 empresas de EE.UU., 2009-2026. Al año siguiente la ganancia
se partió al medio (o peor) en 19 de cada 100 con señal contra 9 sin señal (con dos o más señales, 38). Pero el precio no
rindió distinto a 1 mes, 3 meses ni 1 año: por eso avisa y no decide. La "prueba de la mitad" de la guía no sirvió
(las que la pasaban perdieron la mitad de la ganancia MÁS seguido: 28 contra 13) y no se incluyó.
Límite: casi todas son empresas que siguen cotizando (sesgo de supervivencia).
"""
from __future__ import annotations

from datetime import date

GANANCIA = ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic")
VENTAS = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
          "RevenueFromContractWithCustomerIncludingAssessedTax")
OPERATIVA = ("OperatingIncomeLoss",)
SALTO, BAJA, UNICA = 2.0, 0.0, 1.1  # fijados ANTES de mirar la historia
PE_BAJO = 15


def _dias(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def doce_meses(unidades: list[dict], hasta: str = "9999") -> dict[str, float]:
    """{fin: total de 12 meses}, con lo publicado hasta `hasta` (primera versión de cada dato).
    Cierre de año: el dato anual. Entre medio: año anterior + lo que va del año - lo mismo del año anterior.
    (No suma trimestres: casi ninguna empresa publica el cuarto por separado.)"""
    q: dict[tuple[str, str], tuple[str, float]] = {}
    for x in unidades or []:
        if x.get("start") and x.get("end") and x.get("filed") and x["filed"] <= hasta and x.get("val") is not None:
            k = (x["start"], x["end"])
            q[k] = min(q.get(k, (x["filed"], x["val"])), (x["filed"], x["val"]))
    anual = {k: v for k, (_, v) in q.items() if 350 <= _dias(*k) <= 380}
    out = {e: v for (_, e), v in anual.items()}
    for (s, e), (_, v) in q.items():
        if not 80 <= _dias(s, e) <= 290 or e in out:
            continue
        previo = next((y for y in anual if 0 <= _dias(y[1], s) <= 5), None)  # el año fiscal que terminó justo antes
        if not previo:
            continue
        igual = next((w for (s2, e2), (_, w) in q.items()
                      if abs(_dias(previo[0], s2)) <= 5 and abs(_dias(e2, e) - 365) <= 10), None)
        if igual is not None:
            out[e] = anual[previo] + v - igual
    return dict(sorted(out.items()))


def _hace(serie: dict[str, float], fin: str, anios: int) -> float | None:
    return next((v for e, v in serie.items() if abs(_dias(e, fin) - 365 * anios) <= 15), None)


def _serie(g: dict, claves: tuple, hasta: str) -> dict[str, float]:
    """La etiqueta con el dato más nuevo y, a igual fecha, más historia (las empresas cambian de etiqueta)."""
    xs = [doce_meses(((g.get(k) or {}).get("units") or {}).get("USD") or [], hasta) for k in claves]
    xs = [x for x in xs if x]
    return max(xs, key=lambda x: (max(x), len(x))) if xs else {}


def evaluar(j: dict, hasta: str = "9999") -> dict | None:
    """`j` = companyfacts de la SEC. Cada señal vale True, False o None (no se puede medir)."""
    g = (j.get("facts") or {}).get("us-gaap") or {}
    gan = _serie(g, GANANCIA, hasta)
    if not gan:
        return None
    fin = max(gan)
    hoy = gan[fin]
    out: dict = {"al": fin, "ganancia": hoy, "salto": None, "ventas_baja": None, "unica_vez": None}
    ant = [x for x in (_hace(gan, fin, n) for n in (1, 2, 3, 4)) if x is not None]
    if len(ant) >= 3 and hoy > 0:
        prom = sum(ant) / len(ant)
        out["salto"] = prom <= 0 or hoy / prom >= SALTO
        out["veces"] = round(hoy / prom, 1) if prom > 0 else None
        out["prom_5a"] = (sum(ant) + hoy) / (len(ant) + 1)
    ven = _serie(g, VENTAS, hasta)
    v0, v1 = ven.get(fin), _hace(ven, fin, 1)
    if v0 is not None and v1 and v1 > 0:
        out["ventas_pct"] = round((v0 / v1 - 1) * 100, 1)
        out["ventas_baja"] = v0 / v1 - 1 < BAJA
    op = _serie(g, OPERATIVA, hasta).get(fin)
    if op is not None and hoy > 0:
        out["unica_vez"] = op <= 0 or hoy / op > UNICA
    out["senales"] = [k for k in ("salto", "ventas_baja", "unica_vez") if out[k]]
    out["medidas"] = sum(out[k] is not None for k in ("salto", "ventas_baja", "unica_vez"))
    return out


def frase(t: dict | None) -> str:
    """En criollo, para la ficha en frío. Vacía si no hay ninguna señal."""
    s = (t or {}).get("senales") or []
    if not s:
        return ""
    c = lambda x: str(x).replace(".", ",")
    p = []
    if "salto" in s:
        p.append(f"la ganancia es {c(t['veces'])} veces su promedio de los años anteriores" if t.get("veces")
                 else "gana plata, pero en promedio venía perdiendo")
    if "ventas_baja" in s:
        p.append(f"las ventas bajaron {c(abs(t['ventas_pct']))}% en un año")
    if "unica_vez" in s:
        p.append("parte de la ganancia no viene del negocio (puede ser por única vez)")
    n = 38 if len(s) >= 2 else 19
    return (f"🪤 Chequeo de trampa (dato, sin voto): {'; '.join(p)}. Ojo con fiarse del P/E. Probado: en casos así la ganancia cayó a la"
            f" mitad o peor al año siguiente {n} de cada 100 veces, contra 9 sin señales. El precio no rindió distinto: no es motivo de venta.")
