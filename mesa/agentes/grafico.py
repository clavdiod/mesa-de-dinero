"""36. Datos para dibujar el gráfico de cada papel de tu cartera, como los análisis técnicos: velas de un año,
máximo y mínimo del año, soportes (pisos donde rebotó), resistencias (techos), línea bajista o alcista, y tu plan
(compra, alarma de venta, objetivo). Lo dibuja la app (velas + líneas)."""
from __future__ import annotations


def _pivotes(c: list[float], n: int = 5):
    hi = [i for i in range(n, len(c) - n) if c[i] == max(c[i - n:i + n + 1])]
    lo = [i for i in range(n, len(c) - n) if c[i] == min(c[i - n:i + n + 1])]
    return hi, lo


def _niveles(vals: list[float], precio: float, abajo: bool, tol: float = 0.025) -> list[dict]:
    """Agrupa pivotes cercanos (±2,5%) en niveles y cuenta cuántas veces tocó cada uno."""
    xs = sorted(v for v in vals if (v < precio if abajo else v > precio))
    grupos: list[list[float]] = []
    for v in xs:
        if grupos and abs(v / grupos[-1][-1] - 1) <= tol:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    out = [{"nivel": round(sum(g) / len(g), 2), "toques": len(g)} for g in grupos]
    out.sort(key=lambda d: abs(d["nivel"] / precio - 1))
    return out[:3]


def operaciones_de(tk: str, pos: dict | None, ops, desde: str = "") -> list[dict]:
    """Compras y ventas del papel para marcar en el gráfico: [{f, t: "c"|"v", q, p}] por fecha. Las compras de lo que ya se
    vendió salen de cada venta (fecha y precio de compra)."""
    compras, ventas = {}, {}

    def sumar(d, f, q, p):
        try:
            f, q, p = str(f or "")[:10], float(q or 0), float(p or 0)
        except (TypeError, ValueError):
            return
        if len(f) == 10 and f >= desde and q > 0 and p > 0:
            d[(f, round(p, 2))] = d.get((f, round(p, 2)), 0) + q
    if pos:
        sumar(compras, pos.get("fecha"), pos.get("cantidad"), pos.get("precio"))
    for o in ops if isinstance(ops, list) else []:
        if isinstance(o, dict) and str(o.get("ticker") or "").upper() == tk:
            sumar(ventas, o.get("fecha"), o.get("cantidad"), o.get("precio"))
            sumar(compras, o.get("fecha_compra"), o.get("cantidad"), o.get("compra"))
    out = [{"f": f, "t": t, "q": round(q, 4), "p": p} for t, d in (("c", compras), ("v", ventas)) for (f, p), q in d.items()]
    return sorted(out, key=lambda x: (x["f"], x["t"]))


def armar(velas: list[dict], precio: float, pos: dict | None = None, seg: dict | None = None, proy: dict | None = None,
          ops=None) -> dict | None:
    v = [x for x in velas[-250:] if x.get("cierre")]
    if len(v) < 40:
        return None
    c = [x["cierre"] for x in v]
    hi, lo = _pivotes(c)
    out = {
        "velas": [[x["fecha"], round(x.get("apertura") or x["cierre"], 2), round(x.get("maximo") or x["cierre"], 2),
                   round(x.get("minimo") or x["cierre"], 2), round(x["cierre"], 2)] for x in v],
        "max_1a": round(max(x.get("maximo") or x["cierre"] for x in v), 2),
        "min_1a": round(min(x.get("minimo") or x["cierre"] for x in v), 2),
        "soportes": _niveles([c[i] for i in lo], precio, True),
        "resistencias": _niveles([c[i] for i in hi], precio, False),
    }
    # línea de tendencia: los dos últimos máximos (bajista) o los dos últimos mínimos (alcista)
    if len(hi) >= 2 and c[hi[-1]] < c[hi[-2]]:
        out["linea"] = {"tipo": "bajista", "p1": [v[hi[-2]]["fecha"], round(c[hi[-2]], 2)], "p2": [v[hi[-1]]["fecha"], round(c[hi[-1]], 2)]}
    elif len(lo) >= 2 and c[lo[-1]] > c[lo[-2]]:
        out["linea"] = {"tipo": "alcista", "p1": [v[lo[-2]]["fecha"], round(c[lo[-2]], 2)], "p2": [v[lo[-1]]["fecha"], round(c[lo[-1]], 2)]}
    if pos:
        out["compra"] = float(pos.get("precio") or 0) or None
        out["fecha_compra"] = pos.get("fecha")
    if seg:
        out["objetivo"] = seg.get("objetivo")
        # 23/12: "alarma" es la que está vigente. Antes mostraba como alarma el nivel que la mesa SUGERÍA, aunque no estuviera cargado
        out["alarma"] = seg.get("piso")
        out["alarma_sugerida"] = next((o.get("nivel") for o in seg.get("opciones") or [] if o.get("accion") == "subir_stop"), None)
    if pos:
        from . import recorrido
        plan = recorrido.medir(pos, precio, proy or seg)
        if plan:
            out["plan"] = plan
            out["compra"], out["alarma"] = plan["compra"], plan["alarma"]
            out["objetivo"] = plan["objetivo"] or out.get("objetivo")
        out["ops"] = operaciones_de(str(pos.get("ticker") or "").upper(), pos, ops, v[0]["fecha"])
    return out
