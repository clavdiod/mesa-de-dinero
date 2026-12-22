"""Prima de los CEDEARs en las propuestas de compra (22/12/2026, pedido de Clau).

Antes de proponer la compra de un CEDEAR, mira si en pesos se está pagando el dólar más caro que en el resto:
  prima = dólar implícito del papel (pesos / línea "C") contra la mediana de los CEDEARs, que ya calcula analistas.cedears.
- Hasta `cedear_prima_max_pct` (1%): la propuesta sale igual, con el dato a la vista.
- Más que eso: NO se frena (como señal de baja, "caro" acertó 29% en 114 casos), pero el límite baja al precio arbitrado.
- Sin dato confiable (la línea en dólares no operó, último fuera de las puntas, puntas muy abiertas): se avisa y no se toca nada.
Usa los paneles ya bajados en la ronda: no gasta consultas de IOL.
"""
from __future__ import annotations

from ..nucleo.config import config

PRIMA_MAX = 1.0          # % de prima desde el que se baja el límite
SPREAD_USD_MAX = 2.0     # puntas de la línea en dólares más abiertas que esto: el dólar implícito no es confiable
AIRE_MIN = 0.5           # el límite nuevo tiene que conservar al menos esta parte de la distancia al stop


def _n(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _precio_vigente(t: dict) -> bool:
    """El último operado tiene que estar cerca de las puntas de ahora; si no, es un precio viejo. Sin puntas no se puede saber."""
    c, v, u = t.get("compra"), t.get("venta"), t.get("ultimo")
    if not (c and v and u) or v < c:
        return True
    return c * 0.995 <= u <= v * 1.005


def prima(ctx, tk: str) -> float | None:
    """Prima (+) o descuento (-) en %, o None si no hay dato confiable."""
    med, v = ctx.extra.get("ccl_cedears_mediana"), (ctx.extra.get("ccl_cedears") or {}).get(tk)
    t, usd = ctx.titulo(tk), ctx.titulo(tk + "C")
    if not (med and v and t and usd):
        return None
    c, vta = usd.get("compra"), usd.get("venta")
    # calc.spread_pct devuelve None si la diferencia es absurda; acá eso tiene que descartar el dato, no dejarlo pasar
    abierta = bool(c and vta and (vta / c - 1) * 100 > SPREAD_USD_MAX)
    if abierta or not _precio_vigente(t) or not _precio_vigente(usd):
        return None
    return (v / med - 1) * 100


def ajustar(ctx, p: dict) -> dict:
    """Agrega p['arbitraje'] a la propuesta de un CEDEAR y, si la prima es alta, baja el precio límite. Devuelve la propuesta."""
    tk = str(p.get("ticker") or "")
    t = ctx.titulo(tk) or {}
    pl = p.get("plan") or {}
    ent, stop, obj = pl.get("entrada"), pl.get("stop"), pl.get("objetivo")
    es_linea_usd = tk.endswith(("D", "C")) and ctx.titulo(tk[:-1])  # AAPLD está en dólares; AMD o PLD no
    if t.get("grupo") != "cedears" or es_linea_usd or pl.get("lado", "compra") != "compra" or not ent or not t.get("ultimo"):
        return p
    x = prima(ctx, tk)
    if x is None:
        return {**p, "arbitraje": {"prima_pct": None, "ajustado": False,
                                   "texto": "Dólar implícito: sin dato confiable ahora. Compará con Nueva York antes de comprar."}}
    tope = float((config().get("oportunidades") or {}).get("cedear_prima_max_pct", PRIMA_MAX))
    signo = "+" if x > 0 else ""
    info = {"prima_pct": round(x, 2), "ajustado": False}
    if x <= tope:
        como = "en línea con el resto" if x >= -tope else "más barato que el resto"
        return {**p, "arbitraje": {**info, "texto": f"Dólar implícito: {como} ({signo}{_n(x, 1)}%)."}}
    justo = round(t["ultimo"] / (1 + x / 100), 2)
    base = f"Dólar implícito: pagás {_n(x, 1)}% más que en el resto de los CEDEARs"
    if ent <= justo:
        return {**p, "arbitraje": {**info, "texto": f"{base}, pero el límite ya está por debajo del precio arbitrado ({_n(justo)})."}}
    if stop and justo - stop < AIRE_MIN * (ent - stop):
        return {**p, "arbitraje": {**info, "texto": f"{base}. Precio arbitrado: {_n(justo)}. No se bajó el límite porque quedaría pegado al stop."}}
    plan = {**pl, "entrada": justo}
    if stop:
        plan["riesgo_pct"] = round((justo - stop) / justo * 100, 1)
    if obj:
        plan["recompensa_pct"] = round((obj / justo - 1) * 100, 1)
    out = {**p, "plan": plan, "arbitraje": {**info, "ajustado": True, "entrada_original": ent,
                                            "texto": f"{base}: el límite baja de {_n(ent)} a {_n(justo)}, el precio arbitrado. Si no llega, no se compra."}}
    if stop and obj:
        plan["r_bruto"] = round((obj - justo) / (justo - stop), 2)
        if (p.get("riesgo") or {}).get("r_neto") is not None:
            com = float(config()["capital"]["comision_ida_vuelta_pct"])
            r_neto = ((obj / justo - 1) * 100 - com) / ((1 - stop / justo) * 100 + com)
            out["riesgo"] = {**p["riesgo"], "r_neto": round(r_neto, 2)}
    if p.get("monto_sugerido") and p.get("cantidad_sugerida"):  # la cantidad no cambia: se arriesga un poco menos
        out["monto_sugerido"] = round(p["cantidad_sugerida"] * justo)
    return out
