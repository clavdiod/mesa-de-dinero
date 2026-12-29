"""Cuánto llevás ganado o perdido en el año sobre TODA tu plata, y cuánto falta para tu tope (29/12/2026, pedido de Clau: 5 a 8% anual, en total).

SOLO INFORMA: no vota, no frena compras, no vende, no cambia cantidades ni alarmas, no entra al debate ni al aviso del celular. Frenar o vender al
llegar al tope se probó con la historia y no sirvió (rama claude/prueba-guia-tres, scripts/resultados/frenos_anuales.md).
Cómo cuenta, papel por papel, cada mañana: valor de hoy - valor anterior + ventas anotadas - compras nuevas, con 0,6% de comisión por punta. En dólares
(MEP), que es como se midió el tope, y también en pesos. No hace falta cargar el efectivo: solo la plata total (Ajustes), una vez; si después se vuelve
a cargar (aporte o retiro), lo ganado o perdido en el año no se borra. El 1 de enero arranca de nuevo.
No cuenta dividendos, rentas ni amortizaciones, ni lo que gana o pierde la plata sin invertir (pesos quietos incluidos). Lo dudoso se nombra, no se inventa.
Sin IOL ni IA. Los logs son públicos: acá no se imprime nada de la cartera.
"""
from __future__ import annotations

from collections import Counter

from ..nucleo.config import config
from ..nucleo.simulacion import _factor, _moneda
from .recorrido import _m, _num

CLAVE = "cartera/anual"
SALTO_RARO = 0.6      # de un día para otro: división o dato roto, no se cuenta
COMPRA_RARA = 0.15    # papel nuevo cargado a un precio lejos del de hoy: es una tenencia vieja, cuenta desde hoy


def _cfg() -> dict:
    return {"modo": "apagado", "aviso_pct": 5.0, "tope_pct": 8.0, **(config().get("tope_anual") or {})}


def _posiciones(cartera) -> dict:
    """{ticker: [cantidad, compra promedio o None]}; el mismo papel cargado dos veces se junta."""
    out: dict = {}
    for c in cartera if isinstance(cartera, list) else []:
        c = c if isinstance(c, dict) else {}
        tk, q, pc = str(c.get("ticker") or "").upper(), _num(c.get("cantidad")), _num(c.get("precio"))
        if not tk or not q or q <= 0:
            continue
        q0, p0 = out.get(tk, [0.0, pc])
        out[tk] = [q0 + q, (q0 * p0 + q * pc) / (q0 + q) if p0 and pc else None]
    return out


def _clave_op(o: dict) -> str:
    return "|".join(str(o.get(k)) for k in ("fecha", "ticker", "cantidad", "precio", "compra"))


def _unidad(tk: str, precios: dict, mep: float) -> float:
    """Pesos por cada nominal y punto de precio."""
    p = precios.get(tk) or {}
    base = tk[:-1] if tk[-1:] in ("D", "C") else None
    usd = _moneda(tk, p) == "USD" or bool(base and (precios.get(base) or {}).get("grupo") in ("acciones", "cedears"))
    return _factor(p.get("grupo")) * (mep if usd else 1.0)


def actualizar(e: dict | None, cartera, ops, capital, precios: dict, mep, hoy: str) -> dict | None:
    """Estado nuevo. Correrlo dos veces el mismo día da lo mismo: se rehace desde el día anterior."""
    mep = _num(mep)
    if not mep or not precios:
        return e  # sin dólar o sin precios no se adivina: mañana cuenta los dos días juntos
    if e and e.get("fecha") == hoy:
        e = e.get("anterior")
    pos, com = _posiciones(cartera), float(config()["capital"]["comision_ida_vuelta_pct"]) / 200
    todas = [o for o in (ops if isinstance(ops, list) else []) if isinstance(o, dict) and _num(o.get("cantidad")) and _num(o.get("precio"))]
    n = {"fecha": hoy, "desde": hoy, "usd": 0.0, "ars": 0.0, "base_usd": None, "total": None, "papeles": {}, "ops": dict(Counter(map(_clave_op, todas))), "ojo": {}, "anios": []}
    if e:
        n.update({k: e.get(k) for k in ("desde", "usd", "ars", "base_usd", "total", "anios")}, ojo=dict(e.get("ojo") or {}), papeles=dict(e["papeles"]))
        vistas, nuevas = Counter(e.get("ops") or {}), {}
        n["ops"] = dict(e.get("ops") or {})
        for o in todas:
            k = _clave_op(o)
            if vistas[k] > 0:
                vistas[k] -= 1
            else:
                nuevas.setdefault(str(o.get("ticker") or "").upper(), []).append(o)
    else:
        nuevas = {}
    marcar = lambda que, tk: n["ojo"].__setitem__(que, sorted(set(n["ojo"].get(que) or []) | {tk}))
    n["ojo"].pop("sin_precio", None)
    for tk in sorted(set(pos) | set(n["papeles"]) | set(nuevas)):
        q, pc = pos.get(tk, [0.0, None])
        q0, p0, pc0, u0, v0 = n["papeles"].get(tk) or [0.0, None, None, 0.0, 0.0]
        pr, vs = _num((precios.get(tk) or {}).get("ultimo")), nuevas.get(tk) or []
        if not pr and (q or not vs):
            if q:
                marcar("sin_precio", tk)          # queda como estaba: se cuenta cuando vuelva el precio
            else:
                n["papeles"].pop(tk, None); marcar("sin_venta", tk)
            continue
        pr, u = pr or _num(vs[0]["precio"]), _unidad(tk, precios, mep)
        if e:
            vend = sum(_num(o["cantidad"]) for o in vs)
            entra = sum(_num(o["cantidad"]) * _num(o["precio"]) for o in vs) * (1 - com)
            suma, sale = q + vend - q0, 0.0
            if suma > 1e-9:                         # compró
                costo_v = [_num(o.get("compra")) or pc0 for o in vs]
                sale = q * (pc or 0) + sum(_num(o["cantidad"]) * c for o, c in zip(vs, costo_v)) - q0 * (pc0 or 0) if (pc or not q) and all(costo_v) and (pc0 or not q0) else suma * pr
                lejos = abs(sale / suma / pr - 1)
                if lejos > (COMPRA_RARA if not q0 and not vs else .4):
                    sale = suma * pr; marcar("desde_hoy", tk)
                else:
                    sale *= 1 + com
            elif suma < -1e-9:                      # hay menos y no está la venta anotada
                entra += -suma * pr; marcar("sin_venta", tk)
            if p0 and q and abs(pr / p0 - 1) > SALTO_RARO:
                marcar("raro", tk)
            else:  # el valor de antes va al dólar de antes: si sube el dólar, lo que cotiza en pesos pierde en dólares
                n["ars"] += (q * pr + entra - sale) * u - q0 * (p0 or 0) * u0
                n["usd"] += (q * pr + entra - sale) * u / mep - q0 * (p0 or 0) * v0
            for o in vs:
                k = _clave_op(o); n["ops"][k] = n["ops"].get(k, 0) + 1
        if q:
            n["papeles"][tk] = [q, pr, pc, u, u / mep]  # u: pesos y dólares por punto de precio, de ese día
        else:
            n["papeles"].pop(tk, None)
    if e and e["fecha"][:4] != hoy[:4]:  # el último tramo es del año que terminó; lo de acá en más, del nuevo
        n["anios"] = ([{"anio": e["fecha"][:4], "desde": n["desde"], "usd": round(n["usd"], 2), "pct": round(n["usd"] / n["base_usd"] * 100, 2) if n["base_usd"] else None}] + list(n["anios"] or []))[:10]
        n.update(base_usd=n["base_usd"] + n["usd"] if n["base_usd"] else None, usd=0.0, ars=0.0, desde=hoy, ojo={k: v for k, v in n["ojo"].items() if k == "sin_precio"})
    t = (capital or {}).get("total") if isinstance(capital, dict) else None
    if isinstance(t, dict) and _num(t.get("monto")) and t != n["total"]:
        n["base_usd"] = _num(t["monto"]) / (1 if t.get("moneda") == "USD" else mep) - n["usd"]
        n["total"] = dict(t)
    inv = acc = 0.0
    for tk, (q, p, _, _, uv) in n["papeles"].items():
        v = q * p * uv; inv += v
        acc += v if (precios.get(tk) or {}).get("grupo") in ("acciones", "cedears") else 0
    n.update(invertido_usd=round(inv, 2), acciones_usd=round(acc, 2))
    n["anterior"] = {k: v for k, v in e.items() if k != "anterior"} if e else None
    return n


def lineas(e: dict | None) -> tuple[list[str], str]:
    """(líneas, nivel: '' | 'aviso' | 'tope')"""
    if not e:
        return [], ""
    c = _cfg(); av, tope = float(c["aviso_pct"]), float(c["tope_pct"]); d = f"{e['desde'][8:10]}/{e['desde'][5:7]}"
    sg = lambda x, dec=0: ("-" if x < 0 else "+") + _m(abs(x), dec)
    base = e.get("base_usd")
    if not base or base <= 0:
        return ["📅 Tu tope del año: cargá tu plata total en Ajustes (también la que no está invertida) y acá vas a ver cuánto llevás ganado o perdido en el año y cuánto falta para el "
                f"{_m(tope, 0)}%."], ""
    pct = e["usd"] / base * 100
    out = [f"📅 En el año, desde el {d}: {sg(pct, 1)}% de toda tu plata, en dólares (US$ {sg(e['usd'])}; en pesos, $ {sg(e['ars'])})."]
    nivel = "tope" if pct <= -tope else "aviso" if pct <= -av else ""
    if nivel == "tope":
        out.append(f"🛑 Pasaste tu tope de {_m(tope, 0)}%. Es para revisar papel por papel, no para vender todo: en la historia, vender todo ahí fue lo peor y frenar compras tampoco ayudó.")
    elif nivel:
        out.append(f"⚠️ Te quedan {_m(tope + pct, 1)} puntos hasta tu tope de {_m(tope, 0)}%. Es momento de revisar papel por papel; no es una orden de vender ni de dejar de comprar.")
    else:
        out.append(f"Te quedan {_m(tope + pct, 1)} puntos hasta tu tope de {_m(tope, 0)}%.")
    hoy = base + e["usd"]; i, a = (e[k] / hoy * 100 if hoy > 0 else 999 for k in ("invertido_usd", "acciones_usd"))
    if i > 105:
        out.append("⚠️ Tu cartera vale más que la plata total que cargaste: actualizala en Ajustes, porque así el porcentaje no es real.")
    else:
        t = f"💼 Tenés invertido {_m(i, 0)}% de tu plata; en acciones y CEDEARs, {_m(a, 0)}%."
        if a > 50:
            t += " En la historia de CEDEARs y S&P 500, con cerca de la mitad en acciones 7 a 14 de cada 100 años cerraron 8% abajo; con casi todo, 16 a 26. El año típico dio +3 a +5% y +5 a +10%."
        out.append(t)
    TXT = {"sin_precio": "sin precio, quedan al último que tuve", "sin_venta": "salieron de tu cartera sin venta anotada, no sumo ni resto por eso", "desde_hoy": "los cargaste a un precio lejos del de ese día, cuentan desde que los cargaste",
           "raro": "tuvieron un salto de precio raro, ese día no lo conté"}
    ojo = [f"{TXT[k]}: {', '.join(v)}" for k, v in (e.get("ojo") or {}).items() if v and k in TXT]
    if ojo:
        out.append("Ojo: " + "; ".join(ojo) + ".")
    return out, nivel


def agregar(a, inf: dict, cartera, estado: dict, hoy: str, guardar: bool = True) -> dict:
    """Lo que llama la revisión de la mañana. Clave aparte: no toca líneas, texto ni aviso. Si falla, queda como estaba."""
    if str(_cfg()["modo"]) != "visible":
        return inf
    try:
        antes = a.get(CLAVE)
        e = actualizar(antes, cartera, a.get("usuario/operaciones"), a.get("usuario/capital"), estado.get("precios") or {}, (estado.get("indicadores") or {}).get("mep_al30"), hoy)
        ls, nivel = lineas(e)
        if guardar and e and e is not antes:
            a.put(CLAVE, e)
        return {**inf, "tope_anual": {"lineas": ls, "nivel": nivel}} if ls else inf
    except Exception as ex:
        print(f"[tope anual] {type(ex).__name__}")
        return inf
