"""Entrenador (23/12, pedido de Clau a partir de un afiche de psicología de trading). MODO INFORMA.

No mira el mercado: mira CÓMO se opera. Adaptado a Clau (ideas de más de una semana, pérdida tolerada de hasta 8%, no regalar
ganadoras), no al que opera todos los días. Por reglas, sin IA y sin consultas a IOL.

- Qué pasó con cada venta 20 y 60 ruedas después: ¿convino vender o se regaló suba? (Odean 1998: se venden antes las ganadoras.)
- Cuánto se aguantan las ganadoras y cuánto las perdedoras.
- Hábitos: alarma de venta bajada o sacada, promediar a la baja, vender antes de una semana, perder más de 8%.
- Se juzga de a 20 operaciones, nunca por una.

No vota, no frena y no propone. Lo que le pasa al equipo es sobre la conducta del inversor y NO es un motivo para comprar o vender
un papel: haber vendido más abajo no lo hace mejor compra.
"""
from __future__ import annotations

import statistics as st

PLAZOS = (20, 60)
GRUPO = 20             # se evalúa de a 20 operaciones
MIN_CASOS = 5          # con menos ventas medidas no se saca conclusión
RUEDAS_MINIMAS = 5     # Clau: más de una semana, si no las comisiones se comen la ganancia
PERDIDA_TOPE = 8.0     # Clau: 5-8% como máximo
DIAS_AVISO = 30        # cuánto queda a la vista un aviso de hábito


def _n(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _s(x: float, d: int = 1) -> str:
    return ("+" if x > 0 else "") + _n(x, d) + "%"


def _f(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"


def _num(x) -> float | None:
    try:
        v = float(x)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def juntar(operaciones) -> list[dict]:
    """Ventas parciales del mismo papel, día y compra = una sola operación (precio promedio). La más nueva primero."""
    g: dict[tuple, dict] = {}
    for o in operaciones if isinstance(operaciones, list) else []:
        if not isinstance(o, dict):
            continue
        tk, f = str(o.get("ticker") or "").upper(), str(o.get("fecha") or "")[:10]
        p, q = _num(o.get("precio")), _num(o.get("cantidad"))
        if not (tk and len(f) == 10 and p and q):
            continue
        x = g.setdefault((tk, f, o.get("fecha_compra"), o.get("compra")), {"ticker": tk, "fecha": f, "fecha_compra": str(o.get("fecha_compra") or "")[:10] or None,
                                                                       "compra": _num(o.get("compra")), "cantidad": 0.0, "_pq": 0.0})
        x["cantidad"] += q
        x["_pq"] += p * q
    out = []
    for x in g.values():
        x["precio"] = x.pop("_pq") / x["cantidad"]
        x["resultado_pct"] = round((x["precio"] / x["compra"] - 1) * 100, 2) if x["compra"] else None
        out.append(x)
    return sorted(out, key=lambda x: (x["fecha"], x["ticker"]), reverse=True)


def seguir_venta(o: dict, velas: list[dict], precio_hoy: float | None = None) -> dict:
    """Cuánto se movió el papel desde la venta: a 20 y 60 ruedas y hasta hoy (en % sobre el precio de venta)."""
    vs = [v for v in velas or [] if v.get("fecha") and v.get("cierre")]
    out = {"ticker": o["ticker"], "fecha": o["fecha"], "precio": round(o["precio"], 2), "resultado_pct": o["resultado_pct"],
           "ruedas_tenida": None, "a20": None, "a60": None, "hoy": None, "ruedas": 0}
    antes = [v for v in vs if v["fecha"] <= o["fecha"]]
    if not antes:
        return out
    # velas ajustadas por un split o en otra escala (cada 100 contra cada 1): no se puede comparar con el precio de venta
    if not 0.6 <= antes[-1]["cierre"] / o["precio"] <= 1.6:
        return out
    if o.get("fecha_compra") and vs[0]["fecha"] <= o["fecha_compra"]:
        out["ruedas_tenida"] = sum(1 for v in vs if o["fecha_compra"] < v["fecha"] <= o["fecha"])
    desp = [v for v in vs if v["fecha"] > o["fecha"]]
    out["ruedas"] = len(desp)
    for n in PLAZOS:
        if len(desp) >= n:
            out[f"a{n}"] = round((desp[n - 1]["cierre"] / o["precio"] - 1) * 100, 1)
    ult = desp[-1]["cierre"] if desp else antes[-1]["cierre"]
    p = _num(precio_hoy)
    ult = p if p and 0.6 <= p / ult <= 1.6 else ult
    out["hoy"] = round((ult / o["precio"] - 1) * 100, 1)
    return out


def foto(cartera) -> dict:
    """Lo que hay que recordar de cada posición para notar un cambio en la ronda siguiente."""
    out = {}
    for c in cartera or []:
        tk = str((c or {}).get("ticker") or "").upper()
        if not tk:
            continue
        niveles = [_num(a.get("nivel")) for a in c.get("alertas") or [] if isinstance(a, dict) and a.get("tipo") == "baja"]
        niveles = [x for x in niveles if x]
        out[tk] = {"alarma": max(niveles) if niveles else None, "compra": _num(c.get("precio")), "cantidad": _num(c.get("cantidad")), "fecha": c.get("fecha")}
    return out


def cambios(antes: dict | None, ahora_: dict, hoy: str) -> list[dict]:
    """Hábitos que se ven comparando dos rondas: alarma bajada o sacada y promediar a la baja."""
    out = []
    for tk, n in ahora_.items():
        v = (antes or {}).get(tk)
        if not v:
            continue
        cv, cn = v.get("compra"), n.get("compra")
        if cv and cn and not 0.5 <= cn / cv <= 2:
            continue  # split o carga corregida: cambió la escala de todo
        if (n.get("cantidad") or 0) > (v.get("cantidad") or 0) and cv and cn and cn < cv * 0.999:
            out.append({"fecha": hoy, "ticker": tk, "tipo": "promedio_baja", "texto": f"Compraste más {tk} y tu precio promedio bajó de {_n(cv, 2)} a {_n(cn, 2)}: "
                        "promediar a la baja agranda la apuesta en lo que viene perdiendo."})
        elif v.get("fecha") != n.get("fecha"):
            continue  # es otra compra: plan nuevo
        av, an = v.get("alarma"), n.get("alarma")
        if av and an and an < av * 0.999:
            out.append({"fecha": hoy, "ticker": tk, "tipo": "alarma_bajada", "texto": f"La alarma de venta de {tk} bajó de {_n(av, 2)} a {_n(an, 2)} ({_s((an / av - 1) * 100)}). "
                        "¿Cambió algo del papel o cuesta aceptar la pérdida?"})
        elif av and not an:
            out.append({"fecha": hoy, "ticker": tk, "tipo": "alarma_sacada", "texto": f"{tk} se quedó sin alarma de venta (estaba en {_n(av, 2)})."})
    return out


def _media(xs: list[float]) -> float | None:
    return round(st.mean(xs), 1) if xs else None


def resumen(ventas: list[dict]) -> dict:
    """Sobre las últimas 20 operaciones. Las conclusiones necesitan al menos MIN_CASOS ventas medidas."""
    u = ventas[:GRUPO]
    con = [v for v in u if v["resultado_pct"] is not None]
    gan, per = [v for v in con if v["resultado_pct"] > 0], [v for v in con if v["resultado_pct"] <= 0]
    a20 = [v for v in u if v["a20"] is not None]
    a60 = [v for v in u if v["a60"] is not None]
    g20 = [v["a20"] for v in a20 if (v["resultado_pct"] or 0) > 0]
    tg, tp = [v["ruedas_tenida"] for v in gan if v["ruedas_tenida"] is not None], [v["ruedas_tenida"] for v in per if v["ruedas_tenida"] is not None]
    rap = [v for v in con if v["ruedas_tenida"] is not None and v["ruedas_tenida"] < RUEDAS_MINIMAS]
    gra = [v for v in con if v["resultado_pct"] < -PERDIDA_TOPE]
    r = {"operaciones": len(u), "ganadoras": len(gan), "perdedoras": len(per), "media_ganadoras": _media([v["resultado_pct"] for v in gan]),
         "media_perdedoras": _media([v["resultado_pct"] for v in per]), "medidas_20": len(a20), "media_20": _media([v["a20"] for v in a20]),
         "subieron_20": sum(1 for v in a20 if v["a20"] > 0), "medidas_60": len(a60), "media_60": _media([v["a60"] for v in a60]),
         "ganadoras_medidas_20": len(g20), "ganadoras_media_20": _media(g20),
         "ruedas_ganadoras": _media(tg), "ruedas_perdedoras": _media(tp), "rapidas": len(rap), "pasadas_de_tope": len(gra)}
    ls = []
    if r["operaciones"]:
        ls.append(f"Últimas {r['operaciones']} operaciones: {r['ganadoras']} con ganancia" + (f" ({_s(r['media_ganadoras'])} promedio)" if gan else "")
                  + f" y {r['perdedoras']} con pérdida" + (f" ({_s(r['media_perdedoras'])} promedio)" if per else "") + ", antes de comisiones.")
    if len(a20) >= MIN_CASOS:
        m = r["media_20"]
        ls.append(f"20 ruedas después de vender, {r['subieron_20']} de {len(a20)} papeles estaban más arriba; en promedio, {_s(m)}. "
                  + ("Venís vendiendo antes de tiempo: dejaste suba en la mesa." if m >= 3 else "Vender te convino: después bajaron." if m <= -3 else "Casi parejo: no se ve un problema al vender."))
    elif u:
        ls.append(f"Todavía hay {len(a20)} ventas con 20 ruedas pasadas: con menos de {MIN_CASOS} no saco conclusiones.")
    if len(g20) >= MIN_CASOS and r["ganadoras_media_20"] >= 3:
        ls.append(f"Las que vendiste ganando subieron {_s(r['ganadoras_media_20'])} más en las 20 ruedas siguientes ({len(g20)} casos).")
    if len(tg) >= 3 and len(tp) >= 3 and r["ruedas_perdedoras"] > r["ruedas_ganadoras"] * 1.3:
        ls.append(f"Aguantás más las perdedoras ({_n(r['ruedas_perdedoras'], 0)} ruedas) que las ganadoras ({_n(r['ruedas_ganadoras'], 0)}): es el sesgo más común.")
    if rap:
        ls.append(f"{len(rap)} de {len(con)} {'duró' if len(rap) == 1 else 'duraron'} menos de una semana (tu regla es más de una): " + ", ".join(f"{v['ticker']} {_s(v['resultado_pct'])}" for v in rap[:5]) + ".")
    if gra:
        ls.append(f"{len(gra)} {'perdió' if len(gra) == 1 else 'perdieron'} más de {_n(PERDIDA_TOPE, 0)}% (tu tope): " + ", ".join(f"{v['ticker']} {_s(v['resultado_pct'])}" for v in gra[:5]) + ".")
    r["lineas"] = ls
    return r


def armar(operaciones, cartera, velas_de, precio_de, hoy: str, previo: dict | None = None) -> dict:
    """previo: lo que dejó este agente en la ronda anterior (viaja en ui/estado, no suma escrituras)."""
    from datetime import date, timedelta
    previo = previo or {}
    ventas = []
    for o in juntar(operaciones)[:60]:
        try:
            ventas.append(seguir_venta(o, velas_de(o["ticker"]), precio_de(o["ticker"])))
        except Exception as ex:  # un papel roto no tira los demás
            print(f"[entrenador] una venta no se pudo seguir: {type(ex).__name__}")  # sin el papel: los logs son públicos
    f = foto(cartera)
    nuevos = cambios(previo.get("foto"), f, hoy)
    desde = (date.fromisoformat(hoy) - timedelta(days=DIAS_AVISO)).isoformat()
    avisos = (nuevos + [x for x in previo.get("avisos") or [] if x.get("fecha", "") >= desde])[:20]
    return {"fecha": hoy, "ventas": ventas[:30], "resumen": resumen(ventas), "avisos": avisos, "foto": f}


def dato(e: dict | None, tk: str) -> list[str]:
    """Para el expediente de un papel: conducta del inversor, no opinión sobre el papel."""
    tk = (tk or "").upper()
    out = [x["texto"] for x in (e or {}).get("avisos") or [] if x.get("ticker") == tk][:2]
    v = next((x for x in (e or {}).get("ventas") or [] if x["ticker"] == tk and x["hoy"] is not None and x["ruedas"] >= 1), None)
    if v:
        out.append(f"Ya lo vendió el {_f(v['fecha'])}; desde entonces {_s(v['hoy'])} en {v['ruedas']} ruedas.")
    return out


def lineas_semana(e: dict | None, lunes: str) -> list[str]:
    if not e:
        return []
    return list((e.get("resumen") or {}).get("lineas") or []) + [x["texto"] for x in e.get("avisos") or [] if x.get("fecha", "") >= lunes]
