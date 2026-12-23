"""23/12/2026 (aprobado por Clau): cuánto de lo invertido está en acciones argentinas. MODO INFORMA: no vota, no frena, no cambia cantidades.

Por qué: había tope por sector pero no por país, y los sectores argentinos caen juntos. Prueba con 10 años (rama claude/prueba-tamano,
scripts/probar_tamano.py), carteras al azar de 5 papeles, 3 meses, en dólares. En el peor 10% de los casos perdieron al menos:
5 argentinas 32% · 3 argentinas y 2 de EE.UU. 21% · 2 y 3: 16% · 5 de EE.UU. 11%. Cuando un papel de energía cayó 25% en un mes, el
resto de energía cayó 19% y el resto argentino 16%: cambiar de sector casi no protege.
Mide riesgo, NO dice que Argentina vaya a rendir menos. Por eso no entra al debate de la cartera: no es motivo para vender un papel.

Los bonos argentinos se muestran aparte (la prueba fue con acciones). Sin IA ni consultas a IOL. Los logs son públicos: acá no se
imprime ningún número de la cartera.
"""
from __future__ import annotations

from ..nucleo.config import config
from ..nucleo.simulacion import _factor, _moneda, _tc

ALERTA_PCT = 60.0
ARGENTINAS = ("VIST",)          # cotizan como CEDEAR pero su negocio está en Argentina (se amplía en config/mesa.yaml)
BONOS = {"soberanos", "ons", "letras", "bonos"}
SALTO = 10.0                    # puntos de cambio que el Entrenador señala


def _cfg() -> tuple[float, set[str]]:
    c = config().get("exposicion") or {}
    return float(c.get("alerta_pct", ALERTA_PCT)), {str(x).upper() for x in c.get("cedears_argentinos") or ARGENTINAS}


def _num(x) -> float:
    try:
        v = float(x)
        return v if v > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def clase(tk: str, grupo: str | None) -> str:
    """'accion_ar' | 'bono_ar' | 'afuera'"""
    if grupo == "acciones":
        return "accion_ar"
    if grupo in BONOS:
        return "bono_ar"
    arg = _cfg()[1]
    return "accion_ar" if tk in arg or (tk[-1:] in ("D", "C") and tk[:-1] in arg) else "afuera"


def _valor(ctx, tk: str, cantidad: float, precio: float, t: dict) -> float | None:
    """En pesos. None si cotiza en dólares y falta el MEP (contarlo como pesos daría un porcentaje falso)."""
    mon = _moneda(tk, t)
    tc = _tc(ctx, mon)
    if not cantidad or not precio or not t.get("grupo") or (mon == "USD" and tc <= 1):
        return None
    return cantidad * precio * _factor(t.get("grupo")) * tc


def calcular(ctx, cartera: list[dict] | None, panel: dict | None = None) -> dict | None:
    """panel: última foto guardada {ticker: [precio, var, compra, venta, grupo]}, para lo que no vino en esta ronda."""
    v = {"accion_ar": 0.0, "bono_ar": 0.0, "afuera": 0.0}
    faltan = 0
    for c in cartera or []:
        tk, q = str((c or {}).get("ticker") or "").upper(), _num((c or {}).get("cantidad"))
        if not tk or not q:
            continue
        t = ctx.titulo(tk) or {}
        if not t.get("ultimo"):
            x = (panel or {}).get(tk)
            # la foto no dice la moneda: las líneas en dólares (D y C) no se adivinan
            t = {"ultimo": x[0], "grupo": x[4]} if x and x[0] and not (tk[-1:] in ("D", "C") and tk[:-1] in (panel or {})) else {}
        val = _valor(ctx, tk, q, _num(t.get("ultimo")), t)
        if val is None:
            faltan += 1
        else:
            v[clase(tk, t.get("grupo"))] += val
    total = sum(v.values())
    if total <= 0:
        return None
    pct = v["accion_ar"] / total * 100
    return {"pct": round(pct, 1), "bonos_pct": round(v["bono_ar"] / total * 100, 1), "faltan": faltan,
            "alerta": pct >= _cfg()[0], "_ars": v}


def texto(x: dict | None) -> str:
    if not x:
        return ""
    return (f"Tenés {x['pct']:.0f}% de lo invertido en acciones argentinas"
            + (f" y {x['bonos_pct']:.0f}% en bonos argentinos" if x["bonos_pct"] >= 1 else "") + "."
            + (f" Sin contar {x['faltan']} {'papel' if x['faltan'] == 1 else 'papeles'} sin precio." if x["faltan"] else ""))


def historia(pct: float) -> str:
    """El caso de la prueba más parecido a ese porcentaje."""
    if pct >= 80:
        return "Con las 5 argentinas, 1 de cada 10 veces la cartera perdió 32% o más en 3 meses; con 3 de 5, 21%."
    return "Con 3 de 5 papeles argentinos, 1 de cada 10 veces la cartera perdió 21% o más en 3 meses; con 2 de 5, 16%."


def anotar(ctx, p: dict, x: dict | None) -> dict:
    """Agrega p['exposicion'] a una propuesta: de cuánto a cuánto pasa si se compra con plata nueva. No toca nada más."""
    if not x:
        return p
    tk = str(p.get("ticker") or "").upper()
    t = ctx.titulo(tk) or {}
    monto = _valor(ctx, tk, _num(p.get("cantidad_sugerida")), _num((p.get("plan") or {}).get("entrada")), t)
    if monto is None:
        return p
    k, v = clase(tk, t.get("grupo")), dict(x["_ars"])
    v[k] += monto
    pasa = v["accion_ar"] / sum(v.values()) * 100
    alerta = k == "accion_ar" and pasa >= _cfg()[0]
    txt = f"Acciones argentinas: {x['pct']:.0f}% de lo invertido; con esta compra, {pasa:.0f}%."
    if alerta:
        txt += " Suelen caer juntas aunque sean de otro sector. " + historia(pasa)
    if x["faltan"]:
        txt += f" Sin contar {x['faltan']} {'papel' if x['faltan'] == 1 else 'papeles'} sin precio."
    return {**p, "exposicion": {"antes": x["pct"], "despues": round(pasa, 1), "alerta": alerta, "texto": txt}}


def seguir(x: dict | None, dias: list | None, hoy: str) -> tuple[list, list[str]]:
    """Para el Entrenador: (un valor por día, líneas). Con papeles sin precio no se guarda el día: el salto sería falso."""
    dias = [d for d in dias or [] if d[0] != hoy][-29:]
    if not x:
        return dias, []
    ls = ["🇦🇷 " + texto(x) + (" " + historia(x["pct"]) + " No es motivo para vender lo que tenés: es para mirar antes de sumar otra argentina."
                              if x["alerta"] else "")]
    if not x["faltan"]:
        if dias and abs(x["pct"] - dias[0][1]) >= SALTO:
            ls.append(f"Desde el {dias[0][0][8:10]}/{dias[0][0][5:7]}, las acciones argentinas pasaron de {dias[0][1]:.0f}% a {x['pct']:.0f}% de lo invertido "
                      "(por compras, ventas o precios).")
        dias = dias + [[hoy, x["pct"]]]
    return dias, ls
