"""Oportunidades de hoy: ranking de entradas posibles a corto (1-10 ruedas) y mediano plazo (1-3 meses).

A diferencia del Jefe (estricto, máx. 3 por día), acá se muestra todo lo que está cerca, con semáforo de Riesgo:
verde = pasa todo; amarillo = pasa con advertencias; rojo = Riesgo lo frena hoy (se muestra el motivo).
Cada oportunidad queda como señal medible, así el ranking dice con el tiempo si estos setups ganan plata.
"""
from __future__ import annotations

import statistics as st
from datetime import timedelta

from ..nucleo import calc
from ..nucleo.config import config, sector
from ..nucleo.contexto import Contexto
from ..nucleo.modelos import Plan, Senal
from . import riesgo

# 26/12/2026 (Clau): estas tres ideas quedan SOLO COMO INFORMACIÓN. Se rehicieron día por día con esta misma función, 4 años de CEDEARs
# (4.867 compras) y 9 de acciones argentinas (6.912), con stop, objetivo y comisión: ninguna gana de forma sostenida, y el rebote perdió
# todos los años en los dos mercados (scripts/probar_sin_tres_historia.py, rama claude/prueba-sin-tres-mejores). Se siguen midiendo en
# papel, pero no votan, no salen como oportunidad aprobada y no pueden originar una propuesta.
# setup -> promedio neto por operación (CEDEARs, acciones argentinas)
SOLO_INFORMAN = {
    "Rebote en soporte": (-1.2, -2.1),
    "Quiebre con volumen": (-0.5, 0.1),
    "Tendencia alcista, retroceso a la media": (-0.8, -2.6),
}


def nota_historia(setup: str | None) -> str:
    """Por qué esa idea solo informa. Vacío si la idea sigue votando."""
    x = SOLO_INFORMAN.get(setup or "")
    if not x:
        return ""
    c, a = (f"{v:+.1f}%".replace(".", ",") for v in x)
    return f"solo información: con la historia esta idea no paga la comisión ({c} por compra en CEDEARs, {a} en argentinas)"


def _plan(ctx: Contexto, tk: str, precio: float, stop: float, objetivo: float, ruedas: int) -> Plan:
    vence = (ctx.fecha + timedelta(days=ruedas * 7 // 5)).isoformat()
    return Plan(tk, "compra", round(precio, 4), round(stop, 4), round(objetivo, 4), 1.0, vence)


def _semaforo(ev: dict) -> str:
    if not ev["ok"]:
        return "rojo"
    return "amarillo" if ev["avisos"] else "verde"


def detectar(ctx: Contexto, estado: dict, vetos: set[str]) -> dict:
    com = config()["capital"]["comision_ida_vuelta_pct"]
    corto, mediano = [], []
    tickers = [tk for tk in (ctx.cache.indice if ctx.cache else {}) if ctx.titulo(tk)]
    for tk in tickers:
        t = ctx.titulo(tk)
        velas = ctx.cache.velas(tk)
        if not t.get("ultimo") or len(velas) < 60:
            continue
        precio = t.get("venta") or t["ultimo"]
        cierres = [v["cierre"] for v in velas] + [t["ultimo"]]
        a = calc.atr(velas) or precio * 0.02
        r = calc.rsi(cierres)
        m20, m50, m200 = calc.sma(cierres, 20), calc.sma(cierres, 50), calc.sma(cierres, 200)
        sop = calc.soporte_cercano(velas, precio)
        res = calc.resistencia_cercana(velas, precio)
        vols = [v["volumen"] for v in velas[-20:] if v.get("volumen")]
        vol_rel = (t.get("volumen") or 0) / st.mean(vols) if len(vols) >= 10 and st.mean(vols) else None
        pat10 = calc.patrones_parecidos(cierres, 20, 0.85, (10, 20))
        h10, h20 = pat10["horizontes"].get(10), pat10["horizontes"].get(20)
        casos = pat10["casos"]
        hist_txt = (f"En {casos} gráficos parecidos subió {h10['subas']} veces a 10 ruedas ({h10['promedio_pct']:+.1f}% prom.)"
                    if h10 else "Sin gráficos parecidos suficientes")

        # ---------- CORTO (1-10 ruedas) ----------
        setups = []
        if r is not None and r <= 35 and sop and sop["toques"] >= 2 and precio <= sop["nivel"] * 1.03:
            stop = sop["desde"] - 0.3 * a
            obj = res["nivel"] if res else precio + 2.5 * (precio - stop)
            setups.append(("Rebote en soporte", f"Sobrevendido (RSI {r:.0f}) a {(precio / sop['nivel'] - 1) * 100:.1f}% de un soporte que aguantó {sop['toques']} veces.", stop, obj))
        max20 = max(v["maximo"] for v in velas[-20:])
        if t["ultimo"] > max20 and (vol_rel or 0) >= 1.3:
            stop = max20 - 1.0 * a
            obj = precio + 2.5 * (precio - stop)
            setups.append(("Quiebre con volumen", f"Supera el máximo de 20 ruedas ({max20:,.2f}) con volumen {vol_rel:.1f}x.", stop, obj))
        for nombre, motivo, stop, obj in setups:
            nivel_q = round(max20, 2) if nombre == "Quiebre con volumen" else None
            if stop >= precio:
                continue
            plan = _plan(ctx, tk, precio, stop, obj, 10)
            ev = riesgo.evaluar(ctx, plan, estado, vetos)
            prob = (h10["subas"] / casos) if h10 and casos >= 8 else 0.5
            corto.append({"ticker": tk, "sector": sector(tk), "plazo": "corto", "setup": nombre, "motivo": motivo,
                          "historia": hist_txt, "plan": plan.dict(), "r_neto": round(plan.r_neto(com), 2),
                          "semaforo": _semaforo(ev), "riesgo": ev, "puntaje": round(plan.r_neto(com) * prob, 3),
                          **({"nivel_quiebre": nivel_q} if nivel_q else {})})

        # ---------- MEDIANO (1-3 meses) ----------
        m50_antes = calc.sma(cierres[:-20], 50) if len(cierres) >= 70 else None
        # tendencia de verdad: la media de 50 tiene que venir subiendo (≥1% en 20 ruedas), no un lateral
        # (lección del 20/10: METR estaba encima de sus medias pero lateral entre 2.255 y 2.442 hacía dos meses)
        sube = bool(m50_antes and m50 and m50 >= m50_antes * 1.01)
        if m50 and m200 and sube and precio > m50 > m200 and precio <= m50 * 1.04:
            stop = min(m50 - 1.0 * a, (sop["desde"] if sop else m50 - 1.5 * a))
            obj = precio + 3 * (precio - stop)
            if stop < precio:
                plan = _plan(ctx, tk, precio, stop, obj, 60)
                ev = riesgo.evaluar(ctx, plan, estado, vetos)
                mediano.append({"ticker": tk, "sector": sector(tk), "plazo": "mediano", "setup": "Tendencia alcista, retroceso a la media",
                                "motivo": f"Por encima de sus medias de 50 y 200 ruedas y cerca de la de 50 ({m50:,.2f}): buen punto de entrada en tendencia.",
                                "historia": hist_txt, "plan": plan.dict(), "r_neto": round(plan.r_neto(com), 2),
                                "semaforo": _semaforo(ev), "riesgo": ev, "puntaje": round(plan.r_neto(com) * 0.55, 3)})
        if h20 and casos >= 8 and h20["subas"] / casos >= 0.65 and h20["promedio_pct"] >= 3:
            stop = (sop["desde"] if sop else precio - 2 * a) - 0.3 * a
            obj = precio * (1 + h20["promedio_pct"] / 100 * 1.5)
            if stop < precio < obj:
                plan = _plan(ctx, tk, precio, stop, obj, 40)
                ev = riesgo.evaluar(ctx, plan, estado, vetos)
                mediano.append({"ticker": tk, "sector": sector(tk), "plazo": "mediano", "setup": "La historia acompaña",
                                "motivo": f"En {casos} casos parecidos subió {h20['subas']} veces a 20 ruedas, {h20['promedio_pct']:+.1f}% promedio.",
                                "historia": hist_txt, "plan": plan.dict(), "r_neto": round(plan.r_neto(com), 2),
                                "semaforo": _semaforo(ev), "riesgo": ev, "puntaje": round(plan.r_neto(com) * h20["subas"] / casos, 3)})

    # CEDEARs relativamente baratos por dólar implícito (no necesitan historial).
    # Filtrado: solo líquidos, con un desvío que pague la comisión, y como máximo unos pocos por día
    # (la primera simulación mostró que los poco operados "baratos" no se corrigen solos).
    oc = {"cedear_desvio_min_pct": 3.0, "cedear_monto_min_ars": 20_000_000, "cedear_max": 3,
          **(config().get("oportunidades") or {})}
    med = ctx.extra.get("ccl_cedears_mediana")
    validos = ctx.extra.get("ccl_cedears") or {}  # solo CEDEARs con las dos líneas operadas hoy y desvío creíble
    baratos = []
    if med:
        for s, v in validos.items():
            t = ctx.titulo(s)
            if not t or (t.get("monto") or 0) < oc["cedear_monto_min_ars"]:
                continue
            desvio = (v / med - 1) * 100
            if desvio <= -oc["cedear_desvio_min_pct"]:
                baratos.append((desvio, t, s))
    for desvio, t, s in sorted(baratos, key=lambda x: x[0])[: oc["cedear_max"]]:
        precio = t.get("venta") or t["ultimo"]
        plan = _plan(ctx, s, precio, precio * 0.95, precio * (1 + abs(desvio) / 100 + 0.075), 10)
        ev = riesgo.evaluar(ctx, plan, estado, vetos)
        corto.append({"ticker": s, "sector": "cedears", "plazo": "corto", "setup": "CEDEAR barato por dólar implícito",
                      "motivo": f"Su dólar implícito está {abs(desvio):.1f}% debajo de la mediana: si se normaliza, gana esa diferencia además del subyacente.",
                      "historia": "Sin historial propio (se compara contra el resto de los CEDEARs).", "plan": plan.dict(),
                      "r_neto": round(plan.r_neto(com), 2), "semaforo": _semaforo(ev), "riesgo": ev,
                      "puntaje": round(plan.r_neto(com) * 0.5, 3)})

    orden = {"verde": 0, "amarillo": 1, "rojo": 2}
    for lista in (corto, mediano):
        lista.sort(key=lambda o: (orden[o["semaforo"]], -o["puntaje"]))
    return {"corto": corto[:8], "mediano": mediano[:8]}


def como_senales(ops: dict) -> list[Senal]:
    """Cada oportunidad verde/amarilla queda registrada para medir si el setup gana con el tiempo."""
    out = []
    for plazo, lista in ops.items():
        for o in lista:
            nota = nota_historia(o["setup"])
            if nota:  # sin dirección: se ve qué encontró, pero no suma votos ni puntaje
                out.append(Senal(f"oportunidades_{plazo}", o["ticker"], 0, 0.0, f"{o['setup']}: {o['motivo']} ({nota})",
                                 {"setup": o["setup"], "solo_informa": True}, evaluable=False))
                continue
            if o["semaforo"] != "rojo":
                out.append(Senal(f"oportunidades_{plazo}", o["ticker"], +1, min(1.0, max(0.1, o["puntaje"] / 2)),
                                 f"{o['setup']}: {o['motivo']}", {"setup": o["setup"]}))
    return out


MISMO_CALCULO = {
    "CEDEAR barato por dólar implícito": {"cedears"},
    "Rebote en soporte": {"tecnico"},
    "Quiebre con volumen": {"tecnico", "volumen_flujo"},
    "Tendencia alcista, retroceso a la media": {"tecnico"},
}


def filtrar_por_mesa(ops: dict, por_ticker: dict, vetos: set[str], peso) -> dict:
    """Comité: una oportunidad solo se muestra si OTROS analistas la confirman y nadie la ataca en serio.

    - puntaje de los demás agentes (sin contar al de oportunidades) ≥ confirmacion_min
    - al menos `confirman_min` analistas distintos a favor
    - ningún analista en contra con fuerza ≥ contra_max, sin veto, y semáforo de Riesgo no rojo
    Las que no pasan quedan "en observación": se simulan en papel para medir, pero no se muestran.
    """
    c = {"confirmacion_min": 0.5, "confirman_min": 1, "contra_max": 0.4, **(config().get("comite") or {})}
    for lista in ops.values():
        for o in lista:
            # confirmar tiene que ser OTRO tipo de análisis: el que usa el mismo cálculo no cuenta
            mismo = MISMO_CALCULO.get(o.get("setup"), set())
            otras = [s for s in por_ticker.get(o["ticker"], [])
                     if not s.agente.startswith("oportunidades_") and s.agente not in mismo]
            favor = sorted({s.agente for s in otras if s.direccion > 0 and s.fuerza >= 0.2})
            contra = sorted({s.agente for s in otras if (s.direccion < 0 and s.fuerza >= c["contra_max"]) or s.veto})
            puntaje = sum(s.direccion * s.fuerza * peso(s.agente, s.fuerza) for s in otras if s.direccion)
            motivos = [n] if (n := nota_historia(o.get("setup"))) else []
            if o["semaforo"] == "rojo":
                motivos.append("no pasa Riesgo")
            if o["ticker"] in vetos:
                motivos.append("hecho grave del emisor")
            if contra:
                motivos.append("en contra: " + ", ".join(contra))
            if len(favor) < c["confirman_min"] or puntaje < c["confirmacion_min"]:
                motivos.append("ningún otro analista la confirma" if not favor else "confirmación débil")
            o["mesa"] = {"aprobada": not motivos, "a_favor": favor, "en_contra": contra,
                         "puntaje_otros": round(puntaje, 2), "motivo": "; ".join(motivos)}
    return ops


NOTICIAS_EMPRESA = ("hechos_emisor", "calificadoras")


def _n(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if x < 100 else f"{x:,.0f}".replace(",", ".")


def conclusion(frio: dict | None, precio: float | None, costo_pct: float) -> dict:
    """18/12 (Clau: "dice oportunidad, pero no veo análisis de si está ok el precio o no vale la pena"):
    la respuesta en una línea, arriba de la tarjeta. Sale de la misma ficha en frío que filtra las propuestas del Jefe."""
    if not frio:
        return {"vale": None, "titulo": "Sin historia suficiente para revisar el precio",
                "texto": "La mesa no tiene datos para decir si el precio está bien: revisalo antes de comprar."}
    v, h, u = frio.get("veredicto"), frio.get("historia") or {}, frio.get("subida") or {}
    p = []
    if h:
        p.append(f"En {h['casos']} momentos parecidos de este papel llegó al objetivo {h['llega_obj']}% de las veces y tocó el stop {h['toca_stop']}%; "
                 f"el caso típico terminó {str(h['mediana_pct']).replace('.', ',')}% a un mes.")
    if u:
        p.append(f"Desde precios así suele subir {str(u['tipica_pct']).replace('.', ',')}% en un mes y arriesgás {str(u['riesgo_pct']).replace('.', ',')}% hasta el stop.")
    p.append(f"Entrar y salir cuesta {str(round(costo_pct, 1)).replace('.', ',')}%: por debajo de eso no gana nada.")
    if v == "cara":
        mejor = frio.get("entrada_mejor")
        titulo = "❌ Cara a este precio" + (f": conviene esperar {_n(mejor)} o menos"
                                           + (f" ({(1 - mejor / precio) * 100:.1f}% más abajo)".replace(".", ",") if precio else "") if mejor else "")
        p.insert(0, "Por qué: " + "; ".join(frio.get("entrada_cara") or []) + ".")
        return {"vale": False, "titulo": titulo, "texto": " ".join(p), "mejor": mejor}
    if v == "en contra":
        p.insert(0, "Por qué: " + "; ".join(frio.get("alertas") or []) + ".")
        return {"vale": False, "titulo": "❌ No vale la pena: los números no acompañan", "texto": " ".join(p)}
    if v == "dudosos":
        p.insert(0, "Ojo: " + "; ".join(frio.get("alertas") or []) + ".")
        return {"vale": None, "titulo": "⚠️ Dudosa: un número en contra", "texto": " ".join(p)}
    if h and h["mediana_pct"] < costo_pct:
        return {"vale": None, "titulo": "⚠️ Precio razonable, pero el caso típico apenas paga la comisión", "texto": " ".join(p)}
    return {"vale": True, "titulo": "✅ Precio razonable: los números acompañan", "texto": " ".join(p)}


def decidir(o: dict, c: dict, precio: float | None, no_entrar: dict | None = None) -> dict:
    """18/12 (Clau, TECO2: "es poco claro, ¿se compra o no?"): una sola respuesta arriba de la tarjeta, COMPRAR, ESPERAR o
    NO COMPRAR, con el motivo en una línea y, si es esperar, qué tiene que pasar para comprar.
    - no_entrar: la revisión de compras grandes de HOY dijo no entrar en este papel (dos partes de la mesa no pueden
      decir cosas distintas sin que se vea)."""
    pl = o.get("plan") or {}
    ent = pl.get("entrada")
    nq = o.get("nivel_quiebre")
    v = c.get("vale")

    def r(accion, motivo, cuando=None):
        tit = {"comprar": "✅ COMPRAR", "esperar": "⏳ ESPERAR", "no_comprar": "❌ NO COMPRAR"}[accion]
        return {"accion": accion, "titulo": tit, "motivo": motivo, **({"cuando": cuando} if cuando else {})}

    if v is False:
        mejor = c.get("mejor")
        if mejor:
            return r("esperar", "está cara a este precio.", f"comprá a {_n(mejor)} o menos")
        return r("no_comprar", c.get("titulo", "").replace("❌ ", "").rstrip(".") + ".")
    if nq and precio and precio < nq:
        return r("esperar", f"rompió el máximo de {_n(nq)} pero volvió abajo ({_n(precio)}): la suba no está confirmada.",
                 f"comprá si cierra arriba de {_n(nq)} con volumen")
    if no_entrar:
        mot = "; ".join((no_entrar.get("motivos") or [])[:1])
        return r("esperar", f"la revisión de compras grandes de hoy ({no_entrar.get('hora') or ''}) dijo no entrar"
                 + (f": {mot}" if mot else "") + ".", "que las dos revisiones coincidan")
    if v is None:
        mot = c.get("titulo", "").replace("⚠️ ", "")
        txt = c.get("texto") or ""
        if txt.startswith("Ojo: "):
            mot = txt[5:].split(".")[0]
        return r("esperar", mot.rstrip(".") + ".", f"que el precio confirme arriba de {_n(nq)}" if nq else None)
    if ent and precio and precio > ent * 1.01:
        return r("esperar", f"ya está {(precio / ent - 1) * 100:.1f}% arriba de la compra límite.".replace(".", ",", 1),
                 f"comprá con límite {_n(ent)}")
    return r("comprar", f"los números acompañan. Límite {_n(ent)}, stop {_n(pl.get('stop'))}, objetivo {_n(pl.get('objetivo'))}." if ent else
             "los números acompañan.")


def _no_entrar_hoy(almacen, hoy: str) -> dict[str, dict]:
    if not almacen:
        return {}
    try:
        from .seguimiento_compras import cargar
        return {x["ticker"]: x for x in cargar(almacen) if x.get("fecha") == hoy and not x.get("entrar")}
    except Exception:
        return {}


def revisar_precio(ctx: Contexto, almacen, ops: dict, por_ticker: dict) -> dict:
    """A cada oportunidad que la mesa confirma le suma la ficha en frío (¿precio razonable?, ¿paga el riesgo?, casos
    parecidos del mismo papel, máximo del año, fundamentos y libros). Antes las oportunidades se mostraban solo con el
    gráfico; ahora llevan la misma revisión que una propuesta del Jefe. Las que no valen la pena bajan al final."""
    from . import ficha_frio, estructura
    from . import fundamentos as fu
    com = config()["capital"]["comision_ida_vuelta_pct"]
    try:
        from ..nucleo.reloj import ahora
        no_entrar = _no_entrar_hoy(almacen, ahora().date().isoformat())
    except Exception:
        no_entrar = {}
    for lista in ops.values():
        for o in lista:
            if not (o.get("mesa") or {}).get("aprobada"):
                continue
            tk, pl = o["ticker"], o["plan"]
            try:
                t = ctx.titulo(tk) or {}
                velas = (ctx.cache.velas(tk) if ctx.cache else []) or []
                precio = t.get("ultimo") or pl["entrada"]
                est = estructura.leer(velas[-300:], precio, t.get("grupo")) or {}
                sen = por_ticker.get(tk, [])
                votos = [{"nombre": s.agente, "voto": s.direccion} for s in sen
                         if s.direccion < 0 and s.fuerza >= 0.4 and not s.agente.startswith("oportunidades_")]
                nots = [{"dir": s.direccion, "texto": s.texto, "agente": s.agente} for s in sen
                        if s.agente in NOTICIAS_EMPRESA or (s.agente == "mundo" and str(s.texto).startswith("Noticias de"))]
                f = ficha_frio.ficha(velas[-400:], precio, {**pl, "ticker": tk}, est, votos, t.get("grupo"),
                                     f"clima {ctx.extra.get('clima_estado')}, riesgo país {ctx.riesgo_pais.get('valor')}",
                                     nots, t.get("variacion"), fu.de(almacen, tk) if almacen else None)
                libros = []
                if almacen:
                    try:
                        from .biblioteca import revision_libros
                        libros = revision_libros(almacen, tk, t.get("grupo"))
                    except Exception:
                        pass
                from ..nucleo.calc import spread_pct
                c = conclusion(f, precio, com + (spread_pct(t, getattr(ctx, "hora", None)) or 0))
                o["precio"] = {**c, "veredicto": (f or {}).get("veredicto"), "ficha": ficha_frio.texto(f), "libros": libros,
                               "max_1a": (f or {}).get("max_1a"), "hasta_max_pct": (f or {}).get("hasta_max_pct"),
                               "rango_1m": (f or {}).get("rango_1m")}
                o["decision"] = decidir(o, c, precio, no_entrar.get(tk))
            except Exception as ex:
                print(f"[oportunidades] precio {tk}: {ex}")
    orden = {True: 0, None: 1, False: 2}
    orden_d = {"comprar": 0, "esperar": 1, "no_comprar": 2}
    for lista in ops.values():
        lista.sort(key=lambda o: (orden_d.get((o.get("decision") or {}).get("accion"), 1), orden[(o.get("precio") or {}).get("vale")]))  # estable: dentro de cada grupo queda el orden de antes
    return ops
