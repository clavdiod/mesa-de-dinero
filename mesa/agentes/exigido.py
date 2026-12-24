"""Crecimiento exigido por el precio (24/12/2026, pedido de Clau a partir de la guía de ThenPath): ¿cuánto tiene que crecer la
empresa para que el precio de HOY le rinda 10% por año al que compra?

Es un flujo descontado al revés: 5 años de crecimiento a una tasa que se despeja, después 3% anual para siempre, todo traído a hoy al
10%. Se hace dos veces, con la ganancia de 12 meses y con la caja libre de 12 meses, y se muestra la que MENOS exige: así una empresa
que está invirtiendo mucho (poca caja hoy) no queda como cara solo por eso. "Exigente" = ni siquiera la medida más favorable cierra
con lo que la empresa viene creciendo.

SOLO INFORMA: no vota, no frena, no propone, no entra al debate de la cartera. Sin consultas nuevas a la SEC y sin IOL.
Caja libre = caja del negocio - inversión en equipos - pago en acciones a empleados (es un costo real: licúa al accionista).
No se mide en bancos ni aseguradoras (su caja no se lee así), ni en las que pierden plata, ni en las de afuera de EE.UU. (sin
ganancia por acción en dólares), ni cuando la caja es más del doble de la ganancia (MELI: incluye plata de clientes).

Probado (24/12, scripts/probar_exigido.py): 7.632 balances de 171 empresas de EE.UU., 2009-2026. De las exigentes, la ganancia creció
lo que el precio pedía en 30 de cada 100 (a 3 años), contra 41 de las demás. Pero como inversión NO rindieron menos: igual a 1 mes y
algo más a 1 año (+4,6 puntos de promedio, por unas pocas que subieron muchísimo; le ganaron al S&P 49 de cada 100 contra 46).
Por eso avisa y no decide: no sirve para vender ni para descartar una compra.
Límites: la lista son empresas elegidas hoy (sesgo de supervivencia, que favorece a las caras que salieron bien). La comparación contra
ventas y el corte de caja dudosa se corrigieron después de una primera corrida, al ver ejemplos (AMD, MELI); el resultado no cambió.
"""
from __future__ import annotations

from datetime import date, timedelta

from .ganancia12m import _acciones
from .trampa import GANANCIA, VENTAS, _dias, _hace, _serie, doce_meses

# TASA, LARGO, ANIOS (los de la guía) y EXIGENTE se fijaron antes de mirar la historia
TASA, LARGO, ANIOS = 0.10, 0.03, 5
EXIGENTE = 0.15          # por debajo de esto el pedido es normal, aunque la empresa venga creciendo poco
DUDOSA = 2.0             # caja de más del doble de la ganancia: hay plata que no es del negocio, o un gasto por única vez
MIN, MAX = -0.50, 1.00   # fuera de esto no tiene sentido decir un número
CAJA = ("NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations")
EQUIPOS = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")
EN_ACCIONES = ("ShareBasedCompensation",)
FINANCIERA = ("Deposits", "PremiumsEarnedNet", "InterestAndDividendIncomeOperating")


def valor(base: float, crec: float, tasa: float = TASA, largo: float = LARGO, anios: int = ANIOS) -> float:
    """Cuánto vale hoy una acción que deja `base` por año y crece `crec` durante `anios`, y después `largo` para siempre."""
    t, x = 0.0, base
    for n in range(1, anios + 1):
        x *= 1 + crec
        t += x / (1 + tasa) ** n
    return t + x * (1 + largo) / (tasa - largo) / (1 + tasa) ** anios


def exige(precio: float, base: float | None, tasa: float = TASA, largo: float = LARGO) -> float | None:
    """Crecimiento anual que hace valer `precio`. None si la base no es positiva. Topea en MIN y MAX."""
    if not base or base <= 0 or not precio or precio <= 0:
        return None
    a, b = MIN, MAX
    if valor(base, b, tasa, largo) <= precio:
        return b
    if valor(base, a, tasa, largo) >= precio:
        return a
    for _ in range(50):
        m = (a + b) / 2
        a, b = (m, b) if valor(base, m, tasa, largo) < precio else (a, m)
    return round((a + b) / 2, 4)


def _es_financiera(g: dict, fin: str, hasta: str) -> bool:
    """Usa rubros de banco, broker o aseguradora en sus balances del último año y medio."""
    return any(x.get("end") and x.get("filed", "9999") <= hasta and x.get("val") and 0 <= _dias(x["end"], fin) <= 550
               for k in FINANCIERA for xs in ((g.get(k) or {}).get("units") or {}).values() for x in xs)


def _por_anio(g: dict, claves: tuple, fin: str, dilucion: float, hasta: str) -> float | None:
    """Crecimiento anual POR ACCIÓN de los últimos 3 años (el precio también es por acción). Usa la primera etiqueta
    que tenga las dos puntas: las empresas cambian de etiqueta en el medio (GOOGL)."""
    for k in claves:
        serie = doce_meses(((g.get(k) or {}).get("units") or {}).get("USD") or [], hasta)
        a, b = _hace(serie, fin, 3), serie.get(fin)
        if a is not None and b is not None:
            return round((b / a * dilucion) ** (1 / 3) - 1, 4) if a > 0 and b > 0 else None
    return None


def base(g: dict, fin: str, hasta: str = "9999") -> dict:
    """Lo que no cambia con el precio. `g` = facts["us-gaap"]; `fin` = cierre de la ganancia de 12 meses que usa la mesa."""
    if _es_financiera(g, fin, hasta):
        return {"financiera": True}
    n = _acciones(g, fin, hasta)
    n3 = _acciones(g, (date.fromisoformat(fin) - timedelta(days=1096)).isoformat(), hasta)
    # recompras (o emisiones) de 3 años; si saltó mucho fue un desdoblamiento y no se ajusta
    dil = n3 / n if n and n3 and 0.8 < n3 / n < 1.25 else 1.0
    out = {"ventas_3a": _por_anio(g, VENTAS, fin, dil, hasta), "ganancia_3a": _por_anio(g, GANANCIA, fin, dil, hasta)}
    caja, eq = _serie(g, CAJA, hasta).get(fin), _serie(g, EQUIPOS, hasta).get(fin)
    if caja is not None and eq is not None and n and n >= 1e6:  # sin el dato de inversión no se supone cero
        out["caja_accion"] = round((caja - eq - (_serie(g, EN_ACCIONES, hasta).get(fin) or 0)) / n, 4)
    return out


def evaluar(f: dict, precio: float) -> dict | None:
    """`f` = fundamentos de la mesa (eps_12m, caja_12m y "crec_base")."""
    b = f.get("crec_base")
    if b is None or not precio:
        return None
    if b.get("financiera"):
        return {"motivo": "financiera"}
    x = {"ganancia": exige(precio, f.get("eps_12m")), "caja": exige(precio, f.get("caja_12m"))}
    hay = {k: v for k, v in x.items() if v is not None}
    if not hay:
        return {"motivo": "sin_ganancia"}
    con = min(hay, key=hay.get)
    log = b.get("ventas_3a") if b.get("ventas_3a") is not None else b.get("ganancia_3a")
    eps, caja = f.get("eps_12m") or 0, f.get("caja_12m") or 0
    if eps > 0 and caja > DUDOSA * eps:  # MELI: la caja incluye plata de los clientes. Ninguna de las dos alcanza sola
        return {"motivo": "dudosa", "por_ganancia": x["ganancia"], "por_caja": x["caja"],
                "ventas_3a": b.get("ventas_3a"), "ganancia_3a": b.get("ganancia_3a")}
    return {"exige": hay[con], "con": con, "por_ganancia": x["ganancia"], "por_caja": x["caja"],
            "ventas_3a": b.get("ventas_3a"), "ganancia_3a": b.get("ganancia_3a"),
            # contra las ventas: la ganancia que rebota de un año malo da porcentajes enormes que no se repiten (AMD, 230%)
            "exigente": (hay[con] >= EXIGENTE and hay[con] > log) if log is not None else None}


def _p(x: float) -> str:
    return f"{round(x * 100)}%"


def _pide(x: float) -> str:
    return f"más de {_p(MAX)} por año" if x >= MAX else f"{_p(x)} por año"


def frase(e: dict | None, f: dict | None = None, motivos: bool = False) -> str:
    """En criollo. Con `motivos`, también dice por qué no se pudo medir (para la cartera)."""
    if not e:
        return ""
    if e.get("motivo"):
        if not motivos:
            return ""
        if e["motivo"] == "dudosa":
            y = lambda v: "que no crezca" if v is None or v <= 0 else _pide(v)
            return (f"🧮 Crecimiento exigido: sin un número confiable. Su caja es más del doble de su ganancia (puede tener plata de clientes o un"
                    f" gasto por única vez): según la ganancia el precio pide {y(e['por_ganancia'])}; según la caja, {y(e['por_caja'])}.")
        return "🧮 Crecimiento exigido: no se mide, " + ("es un banco, broker o aseguradora y su caja se lee de otra forma."
                                                       if e["motivo"] == "financiera" else "hoy no gana plata ni le sobra caja.")
    de = "la ganancia" if e["con"] == "ganancia" else "la caja libre"
    if e["exige"] <= 0:
        t = f"el precio se justifica aunque {de} no crezca en 5 años"
    else:
        t = f"para rendirte 10% por año, {de} por acción tiene que crecer {_pide(e['exige'])} durante 5 años"
    otra = e["por_caja"] if e["con"] == "ganancia" else e["por_ganancia"]
    if otra is not None and otra > 0 and otra - e["exige"] >= 0.05:
        t += f" ({'por caja' if e['con'] == 'ganancia' else 'por ganancia'} pide {_pide(otra)})"
    h = [f"{n} {_p(v)}" for n, v in (("ventas", e.get("ventas_3a")), ("ganancia", e.get("ganancia_3a"))) if v is not None]
    if h:
        t += ". En los últimos 3 años creció por año: " + ", ".join(h)
    if e.get("exigente"):
        t += (". ⚠️ El precio pide más de lo que crecen sus ventas. Probado: 30 de cada 100 así lo lograron a 3 años (las demás, 41), pero la"
              " acción no rindió menos: no es motivo de venta")
    if f and (f.get("ciclica") or "salto" in ((f.get("trampa") or {}).get("senales") or [])):
        t += ". Ojo: su ganancia de hoy puede ser un pico y hacer que parezca más barata"
    return f"🧮 Crecimiento exigido (dato, sin voto): {t}. No dice cuándo entrar ni salir."
