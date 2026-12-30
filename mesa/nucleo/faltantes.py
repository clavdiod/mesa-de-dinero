"""22/12/2026: que la mesa no diga "todo bien" cuando en realidad no pudo mirar.

Dos fallas silenciosas encontradas en la revisión del 22/12:
1) El parte decía "Lo tuyo, sin alarmas" aunque el seguimiento de la cartera hubiera fallado o un papel viniera sin precio.
2) Si no llegaba el riesgo país, el tope de bancos y soberanos se apagaba solo (la regla se salteaba sin dato).
No consulta nada: usa lo que la ronda ya tiene y lo guardado. No gasta IOL ni IA.
"""
from __future__ import annotations

from datetime import date

RENTA_FIJA = ("ons", "soberanos", "letras", "bonos", "cauciones", "provinciales")
ABRE = "11:00"   # antes de esta hora BYMA no tiene operaciones reales
RP_MAX_DIAS = 7  # un riesgo país guardado más viejo que esto ya no sirve para decidir


def riesgo_pais_guardado(almacen, hoy: date) -> dict | None:
    """El último riesgo país guardado ({valor, fecha}), el más nuevo entre el del cierre y la serie macro. None si no hay
    ninguno de los últimos RP_MAX_DIAS días."""
    cands = []
    ref = almacen.get("ref/riesgo_pais_cierre") or {}
    cands.append((str(ref.get("fecha") or "")[:10], ref.get("valor")))
    serie = ((almacen.get("macro/series") or {}).get("series") or {}).get("riesgo_pais") or {}
    if serie:
        f = max(serie)
        cands.append((str(f)[:10], serie[f]))
    buenos = []
    for f, v in cands:
        try:
            if v and 0 <= (hoy - date.fromisoformat(f)).days <= RP_MAX_DIAS:
                buenos.append((f, float(v)))
        except (TypeError, ValueError):
            continue
    if not buenos:
        return None
    f, v = max(buenos)
    return {"valor": v, "fecha": f}


def riesgo_pais_tope(ctx) -> float | None:
    """El riesgo país para el tope de bancos y soberanos: el de hoy o, si no llegó, el último guardado. None si no hay
    ninguno (ahí la regla frena). Los agentes que opinan siguen usando solo el dato de hoy."""
    hoy = (getattr(ctx, "riesgo_pais", None) or {}).get("valor")
    return hoy or ((getattr(ctx, "extra", None) or {}).get("riesgo_pais_guardado") or {}).get("valor")


def _es_renta_fija(tk: str, panel_prev: dict, flujos) -> bool:
    x = panel_prev.get(tk)
    base = tk[:-1] if tk[-1:] in ("D", "C") else tk  # AL30D es AL30
    return tk in (flujos or ()) or base in (flujos or ()) or bool(x and len(x) > 4 and x[4] in RENTA_FIJA)


def sin_precio(cartera: list[dict], titulo, panel_prev: dict | None = None, flujos=None) -> list[str]:
    """Acciones y CEDEARs de la cartera que en esta ronda no trajeron precio. Los bonos y ONs no cuentan: pueden no operar
    en todo el día y se tienen para cobrar. Si no se sabe qué es el papel, se avisa (mejor de más que de menos)."""
    out = []
    for c in cartera or []:
        tk = str(c.get("ticker") or "").upper()
        if not tk or not c.get("cantidad") or (titulo(tk) or {}).get("ultimo") or _es_renta_fija(tk, panel_prev or {}, flujos):
            continue
        out.append(tk)
    return list(dict.fromkeys(out))


def sin_seguimiento(cartera: list[dict], titulo, seguimiento: dict | None) -> list[str]:
    """Acciones y CEDEARs con precio que igual quedaron sin seguimiento (falló un paso de la ronda)."""
    out = []
    for c in cartera or []:
        tk = str(c.get("ticker") or "").upper()
        t = titulo(tk) if tk else None
        if t and t.get("ultimo") and c.get("cantidad") and t.get("grupo") not in RENTA_FIJA and tk not in (seguimiento or {}):
            out.append(tk)
    return list(dict.fromkeys(out))


def _lista(tks: list[str]) -> str:
    return ", ".join(tks[:6]) + (f" y {len(tks) - 6} más" if len(tks) > 6 else "")


def ficha_sin_precio(tk: str) -> dict:
    """Lo que muestra la app en vez de "Renta fija: mantener" para una acción o CEDEAR sin precio."""
    return {"ticker": tk, "grupo": None, "consejo": "Vigilar: sin precio", "motivo": "En esta ronda no llegó el precio: la mesa no lo pudo revisar.",
            "proyeccion": "Miralo en tu broker hasta que vuelva el dato."}


def marcar_parte(parte: dict, faltan: list[str], previos: list[dict] | None = None) -> dict:
    """Pone en el parte de la ronda lo que NO se pudo revisar. Suena la primera vez que un papel falta en el día; las rondas
    siguientes queda a la vista pero en silencio (para no mandar el mismo aviso cada 5 minutos). Antes de las 11 no suena:
    muchos papeles todavía no operaron."""
    if not faltan:
        return parte
    aviso = f"⚠️ No pude revisar {_lista(faltan)} de tu cartera en esta ronda (falta el precio o falló un paso): miralo en tu broker."
    out = {**parte, "sin_revisar": faltan, "texto": f"{aviso} {parte.get('texto') or ''}".strip()}
    if parte.get("detalle"):
        out["detalle"] = f"{aviso}\n\n{parte['detalle']}"[:4000]
    if parte.get("nivel") == "sin_cambios":
        out["titulo"] = f"⚠️ Ronda {parte.get('hora') or ''}: no pude revisar {_lista(faltan)}"
        avisados = {tk for p in previos or [] if str(p.get("hora") or "") >= ABRE for tk in p.get("sin_revisar") or []}
        if str(parte.get("hora") or "") >= ABRE and set(faltan) - avisados:
            out["nivel"] = "novedad"
    return out


def es_respaldo(t: dict | None) -> bool:
    """30/12: acción o CEDEAR cuyo precio salió de data912 porque IOL falló (si IOL lo refrescó después, trae su hora)."""
    t = t or {}
    return t.get("fuente") == "data912" and t.get("grupo") in ("acciones", "cedears") and not t.get("fecha")


def sin_compras_de_respaldo(nuevas: list[dict], titulo) -> list[dict]:
    """Con precio de respaldo se cuida lo que tenés, pero no se propone comprar: faltan máximo, mínimo y monto operado."""
    out = []
    for e in nuevas:
        if es_respaldo(titulo(str(e.get("ticker") or ""))):
            print(f"[respaldo] {e.get('ticker')}: no se propone, el precio es de respaldo")
        else:
            out.append(e)
    return out


def avisar_respaldo(parte: dict, cartera: list[dict], titulo) -> dict:
    """Dice en el parte que lo tuyo se revisó con precios de respaldo (no cambia el nivel: no suena por esto)."""
    if not any(es_respaldo(titulo(str(c.get("ticker") or ""))) for c in cartera or []):
        return parte
    aviso = "ℹ️ IOL no respondió: revisé con precios de respaldo (data912) y no propongo compras en esta ronda."
    out = {**parte, "texto": f"{parte.get('texto') or ''} {aviso}".strip()}
    if parte.get("detalle"):
        out["detalle"] = f"{aviso}\n\n{parte['detalle']}"[:4000]
    return out
