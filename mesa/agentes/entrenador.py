"""Entrenador (23/12, pedido de Clau a partir de un afiche de psicología de trading). MODO INFORMA.

No mira el mercado: mira CÓMO se opera. Adaptado a Clau (ideas de más de una semana, pérdida tolerada de hasta 8%, no regalar
ganadoras), no al que opera todos los días. Por reglas, sin IA y sin consultas a IOL.

- Qué pasó con cada venta 20 y 60 ruedas después: ¿convino vender o se regaló suba? (Odean 1998: se venden antes las ganadoras.)
- Separa argentinas de CEDEARs y descuenta el mercado (la mediana de los papeles del mismo grupo en las mismas fechas): el 23/12 el
  promedio de todo junto daba "casi parejo" y tapaba que las argentinas vendidas habían subido y los CEDEARs vendidos, caído.
- Cuánto se aguantan las ganadoras y cuánto las perdedoras, y si lo que se pierde por operación es más de lo que se gana.
- Hábitos: alarma de venta bajada o sacada, promediar a la baja, vender antes de una semana, perder más de 8%.
- Se juzga de a 20 operaciones, nunca por una.

- "La mesa dijo vender y seguís": desde cuándo, y qué pasó desde entonces. Al final cuenta si convino esperar o no.

Por qué NO inventa su propia señal de venta (probado el 23/12/2026: 77 papeles, 8.667 días de papeles que venían subiendo, 20 ruedas
después, contra los demás papeles del mismo día): perder la media de 20 o 50, divergencia de RSI, rechazo en el máximo o caer 6% desde
el máximo no se distinguen del azar; y RSI arriba de 75-80 fue al revés, siguieron subiendo más que el resto. El momento lo dan la
alarma, el objetivo, el plazo y las noticias, que ya mira la mesa; el Entrenador cuida que se cumpla.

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
COSTO = 1.2            # % de comisiones de ida y vuelta
MAYORIA = 0.7          # para concluir algo, al menos 7 de cada 10 casos tienen que ir para el mismo lado (uno solo no arrastra el promedio)
MIN_MERCADO = 10       # papeles del grupo que hacen falta para hablar de "el mercado"
GRUPOS = {"acciones": "Argentinas", "cedears": "CEDEARs"}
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


class Mercado:
    """Cuánto se movió el grupo entre dos fechas: mediana de sus papeles (uno solo que vuela no mueve la vara)."""

    def __init__(self, papeles: dict[str, list[str]] | None, velas_de, precio_de):
        self.papeles, self.velas_de, self.precio_de = papeles or {}, velas_de, precio_de
        self._s: dict[str, tuple[list[str], list[float]]] = {}
        self._m: dict[tuple, float | None] = {}

    def _serie(self, tk: str) -> tuple[list[str], list[float]]:
        if tk not in self._s:
            vs = sorted((str(v["fecha"]), float(v["cierre"])) for v in self.velas_de(tk) or [] if v.get("fecha") and v.get("cierre"))
            self._s[tk] = ([f for f, _ in vs], [c for _, c in vs])
        return self._s[tk]

    def _cierre(self, tk: str, fecha: str) -> float | None:
        from bisect import bisect_right
        fs, cs = self._serie(tk)
        i = bisect_right(fs, fecha) - 1
        # sin vela cerca de la fecha (papel nuevo o hueco largo) no sirve de referencia
        return cs[i] if i >= 0 and _dias(fs[i], fecha) <= 7 else None

    def movio(self, grupo: str | None, desde: str, hasta: str | None) -> float | None:
        """hasta=None: hasta el precio de ahora."""
        k = (grupo, desde, hasta)
        if k not in self._m:
            xs = []
            for tk in self.papeles.get(grupo or "", []):
                a = self._cierre(tk, desde)
                b = self._cierre(tk, hasta) if hasta else _num(self.precio_de(tk))
                if a and b and 1 / 3 < b / a < 3:  # más que eso es un split sin ajustar
                    xs.append((b / a - 1) * 100)
            self._m[k] = round(st.median(xs), 1) if len(xs) >= MIN_MERCADO else None
        return self._m[k]


def _dias(a: str, b: str) -> int:
    from datetime import date
    return (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days


def seguir_venta(o: dict, velas: list[dict], precio_hoy: float | None = None, grupo: str | None = None, mercado: Mercado | None = None) -> dict:
    """Cuánto se movió el papel desde la venta: a 20 y 60 ruedas y hasta hoy (en % sobre el precio de venta)."""
    vs = [v for v in velas or [] if v.get("fecha") and v.get("cierre")]
    out = {"ticker": o["ticker"], "fecha": o["fecha"], "precio": round(o["precio"], 2), "resultado_pct": o["resultado_pct"],
           "ruedas_tenida": None, "a20": None, "a60": None, "hoy": None, "ruedas": 0, "grupo": grupo, "m20": None, "m60": None, "mhoy": None}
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
            out[f"m{n}"] = mercado.movio(grupo, o["fecha"], desp[n - 1]["fecha"]) if mercado else None
    ult = desp[-1]["cierre"] if desp else antes[-1]["cierre"]
    p = _num(precio_hoy)
    ult = p if p and 0.6 <= p / ult <= 1.6 else ult
    out["hoy"] = round((ult / o["precio"] - 1) * 100, 1)
    if mercado and desp:
        out["mhoy"] = mercado.movio(grupo, o["fecha"], None)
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


VENDER = {"vender_todo": "vender todo", "vender_mitad": "vender la mitad"}


def pendientes(previo: dict | None, seguimiento: dict | None, foto_: dict, precio_de, velas_de, hoy: str) -> tuple[list[dict], list[dict]]:
    """(pendientes, cerradas). Pendiente: la mesa sugirió vender y la posición sigue igual. Se cierra si vendiste (no se cuenta) o si la mesa
    dejó de sugerirlo (se guarda cómo te fue por esperar)."""
    antes = {x["ticker"]: x for x in (previo or {}).get("pendientes") or []}
    cerradas = list((previo or {}).get("esperas") or [])
    out = []
    for tk, f in foto_.items():
        s = (seguimiento or {}).get(tk)
        v = antes.get(tk)
        if s is None:
            if v:
                out.append(v)  # en esta ronda no se pudo revisar: no se pierde la cuenta
            continue
        p, acc = _num(precio_de(tk)), s.get("sugerida")
        if v and (f.get("cantidad") or 0) < (v.get("cantidad") or 0) * 0.999:
            v = None  # vendiste (todo o parte): arranca de nuevo si la mesa insiste
        if v and p and not 0.5 <= p / v["precio"] <= 2:
            v = None  # split
        if acc in VENDER and p:
            x = v or {"ticker": tk, "desde": hoy, "precio": p, "cantidad": f.get("cantidad")}
            r = sum(1 for z in velas_de(tk) or [] if x["desde"] < str(z.get("fecha")) < hoy) + (1 if hoy > x["desde"] else 0)
            out.append({**x, "accion": acc, "ruedas": r, "va_pct": round((p / x["precio"] - 1) * 100, 1)})
        elif v and p and v["desde"] < hoy:
            cerradas.insert(0, {"ticker": tk, "desde": v["desde"], "hasta": hoy, "va_pct": round((p / v["precio"] - 1) * 100, 1)})
    return out, cerradas[:GRUPO]


def lineas_pendientes(pend: list[dict], esperas: list[dict]) -> list[str]:
    ls = []
    for x in pend:
        if x["ruedas"] < 1:
            continue  # recién lo dijo hoy: el aviso ya te lo dio la mesa
        ls.append(f"La mesa dice {VENDER[x['accion']]} {x['ticker']} desde el {_f(x['desde'])} y seguís con ella: {_s(x['va_pct'])} en {x['ruedas']} rueda{'s' if x['ruedas'] > 1 else ''}. "
                  + ("Decidilo hoy con el precio de hoy, no con el de tu compra." if x["va_pct"] <= 0 else "Por ahora esperar te convino; revisá si el motivo para vender sigue."))
    if len(esperas) >= MIN_CASOS:
        b = sum(1 for x in esperas if x["va_pct"] > 0)
        ls.append(f"De {len(esperas)} veces que la mesa dijo vender y esperaste hasta que cambió de idea, en {b} te convino (promedio {_s(_media([x['va_pct'] for x in esperas]))}).")
    return ls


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
    if len(gan) >= 3 and len(per) >= 3 and -r["media_perdedoras"] > r["media_ganadoras"]:
        g, q = st.mean(v["resultado_pct"] for v in gan), -st.mean(v["resultado_pct"] for v in per)
        nec = (q + COSTO) / (g + q) * 100
        r["acierto_necesario"] = round(nec)
        ls.append(f"Perdés más cuando errás ({_n(q)}%) de lo que ganás cuando acertás ({_n(g)}%). "
                  + (f"Con las comisiones, así hay que acertar {_n(nec, 0)} de cada 100 para empatar" if nec < 100 else "Con las comisiones, así no alcanza ni acertando siempre")
                  + f"; venís en {_n(len(gan) / len(con) * 100, 0)}. Se arregla dejando correr más las ganadoras o cortando antes las perdedoras.")
    r["grupos"] = {}
    for g_, nom in GRUPOS.items():  # argentinas y CEDEARs por separado: juntas se tapan
        x = [v for v in u if v["grupo"] == g_ and v["hoy"] is not None and v["ruedas"] >= 1]
        if not x:
            continue
        cm = [v for v in x if v["mhoy"] is not None]
        d = {"ventas": len(x), "hoy": _media([v["hoy"] for v in x]), "con_mercado": len(cm), "mercado": _media([v["mhoy"] for v in cm]),
             "exceso": _media([v["hoy"] - v["mhoy"] for v in cm])}
        r["grupos"][g_] = d
        t = f"{nom} que vendiste ({len(x)}): desde entonces {_s(d['hoy'])} en promedio"
        if len(cm) == len(x):
            t += f"; su mercado, {_s(d['mercado'])}. " + (f"Subieron {_n(d['exceso'])} puntos más que el resto" if d["exceso"] > 0 else f"Rindieron {_n(-d['exceso'])} puntos menos que el resto" if d["exceso"] < 0 else "Igual que el resto")
        ls.append(t + (f" (menos de {MIN_CASOS} casos: es un dato, no una conclusión)." if len(x) < MIN_CASOS else "."))
    e20 = [round(v["a20"] - v["m20"], 1) for v in a20 if v["m20"] is not None]
    r["medidas_exceso_20"], r["exceso_20"] = len(e20), _media(e20)
    if len(e20) >= MIN_CASOS:
        m, b = r["exceso_20"], sum(1 for x in e20 if x > 0)
        ls.append(f"Descontando el mercado, 20 ruedas después de vender {b} de {len(e20)} papeles rindieron más que su grupo; en promedio, {_s(m)}. "
                  + ("Venís vendiendo papeles que después le ganan al resto." if m >= 3 and b >= MAYORIA * len(e20)
                     else "Vender esos papeles te convino." if m <= -3 and len(e20) - b >= MAYORIA * len(e20) else "Está repartido: no se ve una tendencia clara."))
    elif u:
        ls.append(f"Todavía hay {len(e20)} ventas con 20 ruedas pasadas para comparar con el mercado: con menos de {MIN_CASOS} no saco conclusiones.")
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


def armar(operaciones, cartera, velas_de, precio_de, hoy: str, previo: dict | None = None,
          seguimiento: dict | None = None, grupo_de=None, papeles: dict[str, list[str]] | None = None) -> dict:
    """previo: lo que dejó este agente en la ronda anterior (viaja en ui/estado, no suma escrituras).
    grupo_de(tk) -> "acciones" / "cedears"; papeles: los de cada grupo, para medir cuánto se movió el mercado."""
    from datetime import date, timedelta
    previo = previo or {}
    ventas = []
    merc = Mercado(papeles, velas_de, precio_de)
    for o in juntar(operaciones)[:60]:
        try:
            ventas.append(seguir_venta(o, velas_de(o["ticker"]), precio_de(o["ticker"]), grupo_de(o["ticker"]) if grupo_de else None, merc))
        except Exception as ex:  # un papel roto no tira los demás
            print(f"[entrenador] una venta no se pudo seguir: {type(ex).__name__}")  # sin el papel: los logs son públicos
    f = foto(cartera)
    nuevos = cambios(previo.get("foto"), f, hoy)
    desde = (date.fromisoformat(hoy) - timedelta(days=DIAS_AVISO)).isoformat()
    avisos = (nuevos + [x for x in previo.get("avisos") or [] if x.get("fecha", "") >= desde])[:20]
    pend, esperas = pendientes(previo, seguimiento, f, precio_de, velas_de, hoy)
    return {"fecha": hoy, "ventas": ventas[:30], "resumen": resumen(ventas), "avisos": avisos, "foto": f,
            "pendientes": pend, "esperas": esperas, "lineas_pendientes": lineas_pendientes(pend, esperas)}


def dato(e: dict | None, tk: str) -> list[str]:
    """Para el expediente de un papel: conducta del inversor, no opinión sobre el papel."""
    tk = (tk or "").upper()
    out = [x["texto"] for x in (e or {}).get("avisos") or [] if x.get("ticker") == tk][:2]
    v = next((x for x in (e or {}).get("ventas") or [] if x["ticker"] == tk and x["hoy"] is not None and x["ruedas"] >= 1), None)
    if v:
        out.append(f"Ya lo vendió el {_f(v['fecha'])}; desde entonces {_s(v['hoy'])} en {v['ruedas']} ruedas"
                   + (f" (su mercado, {_s(v['mhoy'])})." if v.get("mhoy") is not None else "."))
    return out


def lineas_semana(e: dict | None, lunes: str) -> list[str]:
    if not e:
        return []
    return list(e.get("lineas_pendientes") or []) + list((e.get("resumen") or {}).get("lineas") or []) + [x["texto"] for x in e.get("avisos") or [] if x.get("fecha", "") >= lunes]
