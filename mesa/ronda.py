"""Una ronda de la mesa: datos → 13 agentes → debate → Riesgo → Jefe → registro y avisos.

Uso:  python -m mesa.ronda            (decide sola si le toca correr según hora y presupuesto)
      python -m mesa.ronda --forzar   (corre igual, p. ej. botón 'Analizar ahora')
      python -m mesa.ronda --simular  (sin IOL: usa tests/fixtures, para probar)
"""
from __future__ import annotations

import argparse
import os
import re
import time
import hashlib
import json
from collections import Counter
from datetime import date, timedelta

import yaml

from .agentes import adr, analistas, anticipo, con_ia, cripto, economista, panico, radar, informes as informes_mod, oportunidades, riesgo, seguimiento, supervisor, wallstreet
from .datos import gratis
from .datos import eventos as eventos_mod
from .datos.cache import CacheHistorico
from .datos.consumo import Consumo, PresupuestoAgotado
from .nucleo import push
from .nucleo.almacen import almacen_por_defecto
from .nucleo.config import RAIZ, config, sector
from .nucleo.contexto import Contexto
from .nucleo.ia import IA
from .nucleo.modelos import Senal
from .nucleo.pronosticos import RECIENTES
from .nucleo.registro import Registro
from .nucleo.simulacion import Simulador
from .nucleo import combinador
from .nucleo import familias
from .nucleo import faltantes
from .nucleo import calc
from .nucleo.reloj import ahora, en_horario, es_dia_habil, toca_correr


def _eventos() -> list[dict]:
    with open(RAIZ / "config" / "eventos.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def cargar_paneles(iol, consumo: Consumo, almacen, simular: bool, respaldo: bool = False) -> dict[str, list[dict]]:
    """`respaldo` (solo la ronda, no el cierre): si IOL falla, acciones y CEDEARs salen de data912. El cierre no lo usa
    porque data912 no trae máximo, mínimo ni apertura y las velas del día quedarían mal."""
    if simular:
        return json.loads((RAIZ / "tests" / "fixtures" / "paneles.json").read_text(encoding="utf-8"))
    nombres = almacen.get("iol/paneles") or {}   # nombres reales descubiertos por scripts/probar_iol.py
    out: dict[str, list[dict]] = {}
    fallaron = set()
    for p in config()["iol"]["paneles"]:
        clave = f"{p['instrumento']}|{p['panel']}"
        inst, pan = nombres.get(clave, (p["instrumento"], p["panel"]))
        if not consumo.puede_consultar(1):
            break
        try:
            out.setdefault(p["grupo"], []).extend(iol.panel(inst, pan))
        except PresupuestoAgotado:
            break
        except Exception as e:
            print(f"[panel] {clave}: {e}")
            fallaron.add(p["grupo"])
    if respaldo:
        for grupo in ("acciones", "cedears"):
            if grupo in fallaron:
                hay = {t.get("simbolo") for t in out.get(grupo, [])}
                extra = [t for t in gratis.data912(grupo) if t["simbolo"] not in hay]
                out.setdefault(grupo, []).extend(extra)
                print(f"[panel] {grupo}: IOL falló, {len(extra)} precios de respaldo (data912)")
    for grupo in ("ons", "letras", "bonos"):  # gratis, no gastan cupo de IOL (bonos: los de pesos para Renta fija, 29/10)
        if not out.get(grupo):
            out[grupo] = gratis.data912(grupo)
    return out


def refrescar_puntas(ctx: Contexto, iol, consumo: Consumo, tickers: list[str]) -> None:
    """Puntas detalladas solo para Mi lista y posiciones abiertas, con tope por ronda."""
    tope = config()["iol"]["max_puntas_por_ronda"]
    for tk in tickers[:tope]:
        if not consumo.puede_consultar(1):
            return
        try:
            t = iol.cotizacion(tk, plazo=config()["mercado"]["plazo"])
            base = ctx.por_simbolo.get(tk, {})
            ctx.por_simbolo[tk] = {**base, **{k: v for k, v in t.items() if v not in (None, [])}}
        except Exception as e:
            print(f"[puntas] {tk}: {e}")


def origen_precio(t: dict) -> dict:
    """23/12 (pedido de Clau): de dónde sale el precio y cuándo se movió por última vez, para mostrarlo en la web.
    IOL manda una hora propia por papel; data912 (ONs y letras) no manda ninguna: ahí la hora queda en None, no se inventa.
    Si IOL refrescó un papel de data912, el precio y la hora ya son de IOL."""
    f = str(t.get("fecha") or "")[:16]
    if len(f) == 16 and f[10] == "T" and f[:4] >= "2020":
        return {"fuente": "IOL", "operado": f}
    return {"fuente": t.get("fuente") or "IOL", "operado": None}


def _calendario(almacen, ctx, hoy, ops, abiertas, cartera, simular: bool = False) -> list[dict]:
    """Eventos de los próximos 45 días que importan: los de mis activos, oportunidades y los CEDEARs más operados."""
    try:
        base = lambda t: t[:-1] if t.endswith(("D", "C")) and ctx.titulo(t[:-1]) else t
        mios = {base(t) for t in ctx.tickers_lista() + list(abiertas) + [c.get("ticker", "").upper() for c in cartera]}
        mios |= {o["ticker"] for l in (ops or {}).values() for o in l}
        mios |= set((almacen.get("usuario/ons") or {}).keys())
        top = sorted((t for t in ctx.grupo("cedears") if t.get("monto")), key=lambda t: -t["monto"])[:30]
        mios |= {t["simbolo"] for t in top if t.get("simbolo")}
        if not simular:
            _lic = eventos_mod.actualizar_licitaciones(almacen, hoy, ctx.hora or "")
            ctx.extra["licitaciones_noticias"] = _lic.get("noticias")
            ctx.extra["licitaciones_avisos"] = _lic.get("avisos")
        ev = eventos_mod.armar(almacen, hoy, 45, mios)
        for e in ev:
            if e.get("fuente") == "mae" and e.get("tipo") == "cobro":
                continue  # el "mío" de los pagos de MAE se decide por emisor (en armar)
            e["mio"] = e.get("ticker") in mios and e.get("ticker") not in {t["simbolo"] for t in top} or e.get("tipo") in ("macro", "licitacion")
        # todo lo mío primero; del resto (pagos de ONs de otros emisores, etc.) hasta completar 140
        mios_ev = [e for e in ev if e.get("mio") or e.get("tipo") in ("macro", "licitacion")]
        otros = [e for e in ev if e not in mios_ev][: max(0, 140 - len(mios_ev))]
        return sorted(mios_ev + otros, key=lambda e: (e["fecha"], e.get("tipo", "")))
    except Exception as ex:
        print(f"[calendario] {ex}")
        return []


def _aprendizajes() -> list[dict]:
    try:
        return yaml.safe_load((RAIZ / "config" / "aprendizajes.yaml").read_text(encoding="utf-8")) or []
    except Exception:
        return []


def puntaje_ticker(senales: list[Senal], reg: Registro, ctx: Contexto | None = None) -> float:
    """Suma ponderada de las señales. El Economista "enseña": según el contexto macro, a las señales de los
    demás que van a favor del régimen se les cree más y a las que van en contra, menos.
    22/11: cada familia de agentes (gráfico, noticias, macro) cuenta una sola vez por papel (ver nucleo/familias)."""
    reg_eco = (ctx.extra.get("regimen") if ctx else None)
    # 22/11: el que ya "enseña" (multiplica a los demás) en este papel no vota además: si no, el mismo clima pesa dos veces
    ensenan_de: dict[str, set] = {}

    def ensenan(tk: str) -> set:
        if tk not in ensenan_de:
            out = set()
            if ctx:
                grupo = (ctx.titulo(tk) or {}).get("grupo")
                if economista.multiplicador(reg_eco, ctx, tk, 1) != 1.0:
                    out.add("economista")
                if wallstreet.multiplicador(ctx.extra.get("wallstreet"), grupo, 1) != 1.0:
                    out.add("wallstreet")
                if ctx.extra.get("cripto") and cripto.multiplicador(ctx.extra["cripto"].get("btc"), ctx.extra["cripto"].get("ens") or {}, grupo, 1) != 1.0:
                    out.add("cripto")
            ensenan_de[tk] = out
        return ensenan_de[tk]
    aportes = []
    for s in senales:
        if s.direccion and s.agente not in ensenan(s.ticker):
            m = economista.multiplicador(reg_eco, ctx, s.ticker, s.direccion) if s.agente != "economista" else 1.0
            if ctx and s.agente != "wallstreet":
                m *= wallstreet.multiplicador(ctx.extra.get("wallstreet"), (ctx.titulo(s.ticker) or {}).get("grupo"), s.direccion)
            if ctx and s.agente != "cripto" and ctx.extra.get("cripto"):
                m *= cripto.multiplicador(ctx.extra["cripto"].get("btc"), ctx.extra["cripto"].get("ens") or {},
                                          (ctx.titulo(s.ticker) or {}).get("grupo"), s.direccion)
            m = min(MULT_CLIMA_MAX, max(MULT_CLIMA_MIN, m))  # 22/11: los climas juntos mueven a lo sumo ±25%
            if s.agente == "ministro" and (s.datos or {}).get("probada") and ctx and \
                    (ctx.titulo(s.ticker) or {}).get("grupo") in MINISTRO_DOMINIO:
                m *= 1.5  # en bonos y pesos el Ministro decide: su voto probado pesa 50% más
            aportes.append((s.ticker, s.agente, s.direccion * s.fuerza * reg.peso(s.agente, s.fuerza) * m))
    # 22/11: los que miran lo mismo (gráfico, noticias, macro) cuentan una sola vez: vale el más fuerte de cada familia
    por_tk: dict[str, list] = {}
    for tk, ag, v in aportes:
        por_tk.setdefault(tk, []).append((ag, v))
    return round(sum(v for xs in por_tk.values() for _, v in familias.uno_por_familia(xs).values()), 3)


MULT_CLIMA_MIN, MULT_CLIMA_MAX = 0.75, 1.25


# terreno del Ministro: bonos soberanos, letras y ONs (donde la política económica manda)
MINISTRO_DOMINIO = {"soberanos", "letras", "bonos", "ons"}


def _senales_ws(ctx, ws_datos: dict, tickers: list[str]) -> list[Senal]:
    """Opinión del Estratega de Wall Street sobre los CEDEARs que la mesa está mirando."""
    cl = ctx.extra.get("wallstreet")
    if not cl or not ws_datos.get("precios"):
        return []
    ced = [t for t in dict.fromkeys(tickers) if (ctx.titulo(t) or {}).get("grupo") == "cedears"]
    lim = (ctx.fecha + timedelta(days=4)).isoformat()
    bal = {e.get("ticker") for e in ctx.eventos if e.get("tipo") == "balance" and ctx.fecha.isoformat() <= e.get("fecha", "") <= lim}
    try:
        return wallstreet.senales_en(ws_datos["precios"], cl, ctx.fecha.isoformat(), ced, bal)
    except Exception as ex:
        print(f"[wallstreet] {ex}")
        return []


def _ccl_ayer(almacen, hoy):
    ccl = ((almacen.get("macro/series") or {}).get("series") or {}).get("ccl") or {}
    return next((v for f, v in sorted(ccl.items(), reverse=True) if f < hoy.isoformat()), None), ccl


def _radar_detectar(ctx, almacen, hoy, ya) -> list[dict]:
    try:
        ccl_ay, ccl_s = _ccl_ayer(almacen, hoy)
        vivo = {a: gratis.yahoo_vivo(a) for a in set(adr.ADRS.values())}
        ctx.extra["adr_vivo"] = vivo
        ccl_now = (ctx.dolares.get("contadoconliqui") or {}).get("venta")
        fo = adr.foto(ctx, vivo, ccl_now)
        try:  # 24/11: tras un feriado local, base del ADR y del CCL del mismo día que el último cierre local
            fo = adr.base_feriado(fo, ctx, (almacen.get("adr/datos") or {}).get("adrs") or {}, ccl_s, hoy.isoformat())
        except Exception as ex:
            print(f"[radar] base feriado: {ex}")
        brechas = {loc: adr.brecha_vivo(f, ccl_now, fo.get("ccl_ant") or ccl_ay) for loc, f in fo["filas"].items()}
        alertas = radar.detectar(ctx, ya.hour * 60 + ya.minute, brechas, ctx.riesgo_pais_ayer, ccl_ay)
        # --- Anticipador: CEDEARs que todavía no copiaron lo que su acción ya hizo en Nueva York (incluye pre-market) ---
        minuto = ya.hour * 60 + ya.minute
        ced = sorted((t for t in ctx.grupo("cedears") if t.get("simbolo") and not (t["simbolo"][-1:] in ("D", "C") and ctx.titulo(t["simbolo"][:-1]))),
                     key=lambda t: -(t.get("monto") or 0))
        universo = [t["simbolo"] for t in ced[:80]] + [x for x in ctx.tickers_lista() if (ctx.titulo(x) or {}).get("grupo") == "cedears"]
        vivo_us = gratis.yahoo_varios(universo, prepost=True)
        atr = anticipo.atrasos(ctx, vivo_us, ccl_now, ccl_ay, minuto)
        ctx.extra["anticipos"] = atr
        ctx.extra["anticipo_diag"] = {"universo": len(universo), "con_precio_ny": len(vivo_us),
                                      "mayor_atraso": max((abs(x["atraso"]) for x in anticipo.atrasos(ctx, vivo_us, ccl_now, ccl_ay, minuto, 0)), default=None)}
        # --- MAE contra BYMA: mismo bono/ON, distinto precio (gratis, una consulta por ronda) ---
        try:
            from .agentes import mae as _mae
            if 11 * 60 <= minuto <= 17 * 60 + 15:
                tit = {tk: t for tk, t in ctx.por_simbolo.items() if t.get("grupo") in _mae.GRUPOS_RF}
                pares = _mae.comparar(tit, gratis.mae_panel_rf())
                ctx.extra["mae"] = {"hora": ctx.hora, "resumen": _mae.resumen(pares),
                                    "pares": [p for p in pares if p["liquido"]][:25], "comparados": len(pares)}
                ya_tk = {a["ticker"] for a in alertas}
                alertas += [a for a in _mae.alertas(pares) if a["ticker"] not in ya_tk]
        except Exception as ex:
            print(f"[mae] {ex}")
        ya_alertados = {a["ticker"] for a in alertas}
        for a in atr:
            if a["ticker"] in ya_alertados:
                continue
            cuando = "antes de que abra BYMA" if a["antes_de_abrir"] else "en vivo"
            alertas.append({"tipo": "anticipo", "tipos": ["anticipo"], "ticker": a["ticker"], "grupo": "cedears", "valor": a["atraso"],
                            "severidad": a["severidad"],
                            "texto": f"⏩ {a['ticker']}: en Nueva York va {a['us']:+.1f}% ({cuando}); el CEDEAR debería {'subir' if a['atraso'] > 0 else 'bajar'} "
                                     f"{abs(a['atraso']):.1f}% más para acomodarse."})
        # ADRs antes de que abra BYMA: la acción local todavía no operó, todo lo que hizo el ADR es anticipo
        if minuto < 11 * 60:
            for loc, b in brechas.items():
                if b is not None and abs(b) >= 2 and loc not in ya_alertados:
                    alertas.append({"tipo": "anticipo", "tipos": ["anticipo"], "ticker": loc, "grupo": "acciones", "valor": b,
                                    "severidad": "alta" if abs(b) >= 4 else "media",
                                    "texto": f"⏩ {loc}: su ADR en Nueva York va {b:+.1f}% antes de que abra BYMA: debería abrir {'arriba' if b > 0 else 'abajo'}."})
        # registro del día para la estadística propia (precio de referencia = primer precio operable en BYMA)
        reg_a = almacen.get(f"anticipo/{hoy.isoformat()}") or {}
        for a in atr:
            r = reg_a.setdefault(a["ticker"], {"hora": ctx.hora, "atraso": a["atraso"], "ref": None})
            if r["ref"] is None and minuto >= 11 * 60 + 5:
                r["ref"] = (ctx.titulo(a["ticker"]) or {}).get("ultimo")
        for tk, r in reg_a.items():  # los que se marcaron antes de abrir toman referencia en la primera ronda con BYMA abierto
            if r["ref"] is None and minuto >= 11 * 60 + 5:
                r["ref"] = (ctx.titulo(tk) or {}).get("ultimo")
        if reg_a:
            almacen.put(f"anticipo/{hoy.isoformat()}", reg_a)
        return sorted(alertas, key=lambda a: (a["severidad"] != "alta", a["tipo"] != "anticipo", -abs(a["valor"])))
    except Exception as ex:
        print(f"[radar] {ex}")
        return []


def _radar_investigar(ctx, almacen, hoy, alertas: list[dict], por_ticker: dict) -> tuple[list[dict], list[dict]]:
    """Investiga cada alerta (máx. 10) y devuelve (investigaciones, avisos para el celular de las graves y nuevas)."""
    from .nucleo.config import emisores
    nombres = {"tecnico": "Técnico", "historiador": "Historiador", "fuerza_relativa": "Fuerza relativa", "volumen_flujo": "Volumen y flujo",
               "economista": "Economista", "wallstreet": "Wall Street", "cripto": "Cripto", "adr": "Noche de Nueva York", "panico": "Comprador de pánico",
               "mundo": "Corresponsal (mundo)", "ministro": "Ministro (política económica)", "ganadores": "Cazador de ganadores", "profesionales": "Herramientas de Wall Street", "combinaciones": "Combinaciones (historia)", "anticipador_arg": "Anticipador ARG", "anticipador_mundo": "Anticipador Mundo", "acciones": "Acciones", "cedears": "CEDEARs", "soberanos": "Soberanos", "ons": "ONs", "macro_dolar": "Macro / dólar",
               "noticias": "Noticias", "hechos_emisor": "Hechos del emisor", "calificadoras": "Calificadoras",
               "oportunidades_corto": "Oportunidades (corto)", "oportunidades_mediano": "Oportunidades (mediano)"}
    cache_n = almacen.get(f"radar/noticias/{hoy.isoformat()}") or {}
    busquedas = 0
    out = []
    for a in alertas[:10]:
        tk = a["ticker"]
        em = emisores().get(tk[:-1] if tk.endswith("D") and tk[:-1] in emisores() else tk) or {}
        clave = (em.get("clave") or em.get("nombre") or "").lower()
        from .agentes.mundo import titular_valido as _tv
        notis = [n for n in ctx.noticias if clave and _tv(n.get("titulo", ""), clave, tk)]
        if not notis and a["grupo"] != "macro" and a["severidad"] == "alta" and busquedas < 3:
            if tk not in cache_n:
                q = em.get("nombre") or tk
                cache_n[tk] = [{"titulo": n["titulo"], "link": n.get("link")} for n in gratis.buscar_noticias(f'"{q}"', horas=48, max_items=5)
                               if _tv(n["titulo"], (em.get("clave") or q).lower(), tk)]
                busquedas += 1
            notis = cache_n.get(tk) or []
        out.append(radar.investigar(a, ctx, por_ticker, notis, nombres))
    if busquedas:
        almacen.put(f"radar/noticias/{hoy.isoformat()}", cache_n)
    # historial del día (primera vez que se vio cada alerta) y avisos de las graves nuevas
    hist = almacen.get(f"radar/{hoy.isoformat()}") or {}
    avisos = []
    for r in out:
        k = r["ticker"]
        if k not in hist:
            hist[k] = {"primera": ctx.hora, "texto": r["texto"], "severidad": r["severidad"]}
            if r["severidad"] == "alta":
                avisos.append({"fecha": hoy.isoformat(), "hora": ctx.hora, "ticker": f"{k} (radar)",
                               "texto": f"📡 {r['texto']} {r['conclusion']}"})
        r["primera"] = hist[k]["primera"]
    almacen.put(f"radar/{hoy.isoformat()}", hist)
    return out, avisos


def _senales_mundo(ctx, almacen, hoy, minuto: int, refrescar: bool, simular: bool) -> list[Senal]:
    """Corresponsal: noticias del mundo y de empresas. Lee los portales cada 30 minutos (gratis); en el resto de
    las rondas usa lo último guardado. Lleva su propia estadística por tema para aprender qué titulares anticipan."""
    if simular:
        return []
    try:
        from .agentes import mundo
        from .nucleo.config import emisores
        guardado = almacen.get("mundo/ultimo") or {}
        if refrescar or guardado.get("fecha") != hoy.isoformat():
            tit = mundo.leer()
            temas = mundo.detectar_temas(tit)
            conteos = mundo.marcar_novedad(temas, guardado.get("conteos") or {}, hoy.isoformat())
            emp = mundo.detectar_empresas(tit, mundo.claves_empresas(emisores()))
            guardado = {"fecha": hoy.isoformat(), "hora": ctx.hora, "titulares": len(tit), "temas": temas, "empresas": emp,
                        "conteos": conteos}
            almacen.put("mundo/ultimo", guardado)
        existe = lambda tk: ctx.titulo(tk) is not None
        stats = almacen.get("mundo/stats") or {}
        sens = mundo.senales(guardado.get("temas") or [], guardado.get("empresas") or [], existe, stats)
        ctx.extra["mundo_senales"] = sens
        ctx.extra["mundo"] = {**{k: v for k, v in guardado.items() if k != "conteos"}, "stats": stats}
        ctx.extra["mundo_alertas"] = mundo.alertas_radar(guardado.get("temas") or [], guardado.get("empresas") or [], existe)
        if minuto >= 11 * 60 + 5:  # anotación con precio de BYMA abierto, para la estadística propia
            log = almacen.get("mundo/log") or []
            if mundo.anotar(log, sens, lambda tk: (ctx.titulo(tk) or {}).get("ultimo"), hoy.isoformat()):
                almacen.put("mundo/log", log[-1500:])
        return sens
    except Exception as ex:
        print(f"[mundo] {ex}")
        return []


def _noticias_papeles(ctx, almacen, hoy, tks: list[str], simular: bool) -> list[Senal]:
    """Corresponsal en el debate: busca las noticias de cada papel que se debate (máx. 6 búsquedas por ronda,
    cada papel se vuelve a buscar a las 2 horas). Gratis: Google Noticias + nombre de la empresa en Yahoo."""
    if simular or not tks:
        return []
    try:
        from .agentes import mundo
        from .nucleo.config import emisores, ticker_base
        cache = almacen.get("mundo/papeles") or {}
        if cache.get("fecha") != hoy.isoformat():
            cache = {"fecha": hoy.isoformat(), "papeles": {}}
        nombres = almacen.get("mundo/nombres") or {}
        ahora_min = int(ctx.hora[:2]) * 60 + int(ctx.hora[3:5]) if ctx.hora else 0
        busquedas, cambio_n = 0, False
        out = []
        for tk in tks:
            t = ctx.titulo(tk) or {}
            base = ticker_base(tk)
            if t.get("grupo") == "cedears" and tk[-1:] in ("D", "C") and ctx.titulo(tk[:-1]):
                base = tk[:-1]
            if t.get("grupo") not in ("acciones", "cedears", "ons"):
                continue
            info = cache["papeles"].get(base)
            vieja = not info or ahora_min - info.get("minuto", 0) >= 120
            if vieja and busquedas < 6:
                local = t.get("grupo") in ("acciones", "ons") or base in emisores()
                nombre = (emisores().get(base) or {}).get("nombre") or nombres.get(base)
                if not nombre and not local:
                    nombre = mundo.nombre_yahoo(base)
                    if nombre:
                        nombres[base], cambio_n = nombre, True
                info = {**mundo.noticias_papel(base, nombre, local), "minuto": ahora_min, "hora": ctx.hora}
                cache["papeles"][base] = info
                busquedas += 1
            if info:
                s = mundo.senal_papel(base, info, almacen.get("mundo/stats") or {})
                out.append(Senal(s.agente, tk, s.direccion, s.fuerza, s.texto, s.datos, evaluable=s.evaluable))
        if busquedas:
            almacen.put("mundo/papeles", cache)
        if cambio_n:
            almacen.put("mundo/nombres", nombres)
        return out
    except Exception as ex:
        print(f"[mundo papeles] {ex}")
        return []


def _senales_ministro(ctx, almacen, hoy, simular: bool) -> list[Senal]:
    """El Ministro: reservas, compras del BCRA, tasa real, inflación, dólar y pagos de deuda (API del BCRA, gratis).
    Las series se bajan una vez por día; los titulares del Ministro cada 2 horas."""
    if simular:
        return []
    try:
        from .agentes import ministro
        guard = almacen.get("ministro/series") or {}
        if guard.get("fecha") != hoy.isoformat():
            ser = ministro.bajar_series(hoy - timedelta(days=400), hoy)
            if sum(len(v) for v in ser.values()) > 100:
                guard = {"fecha": hoy.isoformat(), "series": ser}
                almacen.put("ministro/series", guard)
        series = guard.get("series") or {}
        f = ministro.foto(series, hoy.isoformat())
        prueba = almacen.get("ministro/prueba") or {}
        notis = almacen.get("ministro/noticias") or {}
        minuto = int(ctx.hora[:2]) * 60 + int(ctx.hora[3:5]) if ctx.hora else 0
        if notis.get("fecha") != hoy.isoformat() or minuto - notis.get("minuto", 0) >= 120:
            tit = gratis.buscar_noticias("Caputo ministro de Economía", horas=48, max_items=8)
            tes = gratis.buscar_noticias("licitación del Tesoro rollover", horas=168, max_items=8)
            notis = {"fecha": hoy.isoformat(), "minuto": minuto, "titulares": [{"titulo": n["titulo"], "link": n.get("link")} for n in tit[:6]],
                     "rollover": ministro.rollover(tes)}
            almacen.put("ministro/noticias", notis)
        f["rollover"] = notis.get("rollover")
        ctx.extra["ministro"] = {**ministro.lectura(f, prueba.get("activas")), "titulares": notis.get("titulares") or [],
                                 "prueba": {k: {"casos": v["casos"], "acierto": round(v["aciertos"] / v["casos"] * 100, 1),
                                                "promedio": round(v["suma_ret"] / v["casos"], 2), "activa": (prueba.get("activas") or {}).get(k)}
                                            for k, v in (prueba.get("stats") or {}).items() if v.get("casos")}}
        # mira tu cartera: una opinión por papel (y voto cuando hay una regla probada detrás)
        ons_u = ctx.extra.get("ons_usuario") or {}
        desc = lambda tk: (ons_u.get(tk) or {}).get("emisor") or (ctx.titulo(tk) or {}).get("descripcion") or ""
        op = ministro.opinion_cartera(f, ctx.cartera or [], lambda tk: (ctx.titulo(tk) or {}).get("grupo"), desc, prueba.get("activas"))
        ctx.extra["ministro"]["cartera"] = op
        sens = ministro.senales(f, lambda tk: ctx.titulo(tk) is not None, prueba.get("activas"))
        ya = {s.ticker for s in sens}
        for o in op:
            if o["ticker"] not in ya:
                sens.append(Senal("ministro", o["ticker"], o["dir"], 0.45 if o["dir"] else 0.0, f"Ministro: {o['texto']}",
                                  {"regla": "cartera", "probada": bool(o["dir"])}, evaluable=bool(o["dir"])))
        return sens
    except Exception as ex:
        print(f"[ministro] {ex}")
        return []


def _senales_panico(ctx, almacen, ws_datos, simular) -> list[Senal]:
    """Comprador de pánico: CEDEARs (dólares, con VIX y S&P) y acciones locales (con el riesgo país)."""
    if simular:
        return []
    try:
        out = []
        if ws_datos.get("precios"):
            ced = [t for t in ws_datos["precios"] if ctx.titulo(t)]
            out += panico.senales_cedears(ws_datos["precios"], ws_datos.get("indices") or {}, ctx.fecha.isoformat(), ced)
        rp = dict(((almacen.get("macro/series") or {}).get("series") or {}).get("riesgo_pais") or {})
        if ctx.riesgo_pais.get("valor"):
            rp[ctx.fecha.isoformat()] = ctx.riesgo_pais["valor"]
        loc = [t for t in (ctx.cache.indice if ctx.cache else {}) if (ctx.titulo(t) or {}).get("grupo") == "acciones"]
        velas = {t: ctx.cache.velas(t) for t in loc}
        out += panico.senales_locales(velas, rp, ctx.fecha.isoformat(), {t: ctx.titulo(t)["ultimo"] for t in loc if ctx.titulo(t).get("ultimo")})
        return out
    except Exception as ex:
        print(f"[panico] {ex}")
        return []


def _senales_adr(ctx, almacen, hoy, ya, simular) -> list[Senal]:
    """Noche de Nueva York: brecha de los ADRs contra la acción local. Los ADRs se bajan una vez por día (Yahoo, gratis)."""
    if simular:
        return []
    try:
        datos = almacen.get("adr/datos") or {}
        if datos.get("fecha") != hoy.isoformat():
            datos = {"fecha": hoy.isoformat(), "adrs": {a: gratis.yahoo(a, "3mo") for a in set(adr.ADRS.values())}}
            almacen.put("adr/datos", datos)
        ccl = ((almacen.get("macro/series") or {}).get("series") or {}).get("ccl") or {}
        sen, tabla = adr.senales_en(ctx, datos, ccl, ya.hour * 60 + ya.minute)
        # 27/11: el 26/11 Nueva York no operó (Acción de Gracias): no hubo "noche" que comparar y el agente calla con razón
        if not sen and adr.ny_sin_rueda(datos.get("adrs") or {}, ctx.cache.velas("GGAL") if ctx.cache else [], hoy.isoformat()):
            ctx.extra.setdefault("vigia_libres", set()).add("adr")
        # histórico propio: una foto por ronda (ADR en vivo, acción local, CCL) para armar estadística
        vivo = ctx.extra.get("adr_vivo") or {a: gratis.yahoo_vivo(a) for a in set(adr.ADRS.values())}
        # mismo CCL que la serie histórica (dolarapi/argentinadatos), para no mezclar fuentes en la brecha
        ccl_now = (ctx.dolares.get("contadoconliqui") or {}).get("venta") or ctx.extra.get("ccl_al30")
        fo = adr.foto(ctx, vivo, ccl_now)
        fo = adr.base_feriado(fo, ctx, datos.get("adrs") or {}, ccl, hoy.isoformat())  # 24/11: tras un feriado local
        if fo["filas"]:
            clave = f"adr/fotos/{hoy.isoformat()}"
            fotos = (almacen.get(clave) or []) + [fo]
            almacen.put(clave, fotos[-120:])
        ccl_ant = next((v for f, v in sorted(ccl.items(), reverse=True) if f < hoy.isoformat()), None)
        en_vivo = sorted(({"ticker": loc, "adr": adr.ADRS[loc], "brecha": adr.brecha_vivo(f, ccl_now, fo.get("ccl_ant") or ccl_ant)}
                          for loc, f in fo["filas"].items()), key=lambda x: -abs(x["brecha"] or 0))
        ctx.extra["adr_tabla"] = {"hora": ctx.hora, "filas": sorted(tabla, key=lambda x: -abs(x["resta"])) if tabla else [],
                                  "vivo": [x for x in en_vivo if x["brecha"] is not None],
                                  "estadistica": almacen.get("adr/estadistica")}
        return sen
    except Exception as ex:
        print(f"[adr] {ex}")
        return []


def _senales_cripto(ctx, almacen, reg, senales, tickers, simular) -> list[Senal]:
    """Agente Cripto: Bitcoin + dólar cripto. Aprende del agente con mejor historial (mayor voto calibrado)."""
    if simular:
        return []
    try:
        datos = almacen.get("cripto/datos") or {}
        ens = almacen.get("ranking/ensenanza_cripto") or {}
        btc = cripto.lectura_btc(datos.get("btc") or [], ctx.fecha.isoformat())
        dc = (ctx.dolares.get("cripto") or {}).get("venta")
        ccl = ctx.extra.get("ccl_al30") or (ctx.dolares.get("contadoconliqui") or {}).get("venta")
        brecha = (dc / ccl - 1) * 100 if dc and ccl else None
        cal = {a: c.get("factor") or 0 for a, c in (reg.calibracion or {}).items() if a != "cripto"}
        mejor = max(cal, key=cal.get) if cal and max(cal.values()) >= 1 else None
        otras: dict[str, list] = {}
        for s in senales:
            otras.setdefault(s.ticker, []).append(s)
        nombre_mejor = {"wallstreet": "el Estratega de Wall Street"}.get(mejor, mejor)
        cl = cripto.clase(btc, brecha, nombre_mejor, ens)
        ctx.extra["cripto"] = {**cl, "btc": btc, "brecha": round(brecha, 2) if brecha is not None else None, "ens": ens}
        sen = cripto.senales_en(btc, brecha, ctx, [t for t in tickers if ctx.titulo(t)], ens, otras, mejor)
        for s in sen:
            s.texto = s.texto.replace(f" {mejor}, el de", f" {nombre_mejor}, el de") if mejor else s.texto
        return sen
    except Exception as ex:
        print(f"[cripto] {ex}")
        return []


def _series_macro(almacen, hoy) -> dict:
    """Series macro guardadas; se refrescan una vez por día (4 consultas gratis a argentinadatos)."""
    guardado = almacen.get("macro/series") or {}
    if guardado.get("fecha") == hoy.isoformat():
        return guardado.get("series") or {}
    series = gratis.series_macro()
    if any(series.values()):
        almacen.put("macro/series", {"fecha": hoy.isoformat(), "series": series})
        return series
    return guardado.get("series") or {}


def respaldo_tarde(dt) -> bool:
    """Un respaldo de GitHub que llega más de una hora después del cierre ya no sirve: solo mandaría avisos viejos."""
    h, m = (int(x) for x in str(config()["mercado"]["cierre"]).split(":")[:2])
    return dt.hour * 60 + dt.minute > h * 60 + m + 60


def correr(forzar: bool = False, simular: bool = False) -> dict:
    almacen = almacen_por_defecto()
    ya = ahora()
    hoy = ya.date()
    consumo = Consumo(almacen)

    pedido = None if simular else almacen.get("ui/pedido_analisis")
    if pedido and not forzar and es_dia_habil(hoy, almacen) and en_horario(ya):
        forzar = True  # botón "Analizar ahora" de la web
        almacen.put("ui/pedido_analisis", None)
    if not simular and not forzar:
        if not es_dia_habil(hoy, almacen):
            return {"corrio": False, "motivo": "día no hábil"}
        if consumo.solo_cierre():
            return {"corrio": False, "motivo": f"consumo IOL {consumo.pct:.0f}%: solo ronda de cierre"}
        if not toca_correr(ya, consumo.factor_frecuencia()) and not os.environ.get("RESPALDO"):
            return {"corrio": False, "motivo": "no toca en este horario"}

    # Cloudflare KV gratis: ~1.000 escrituras por día. Lo que no es urgente se guarda cada 30 minutos.
    minuto_dia = ya.hour * 60 + ya.minute
    cada30 = bool(forzar or simular or minuto_dia % 30 < 5 or minuto_dia >= 16 * 60 + 55)
    if not simular and not forzar and os.environ.get("RESPALDO"):
        # 25/11: el respaldo de las 17:52 llegó a las 19:26 (GitHub atrasa el schedule) y mandó un aviso con el
        # mercado cerrado. Pasada una hora del cierre, el respaldo no hace nada.
        if respaldo_tarde(ya):
            return {"corrio": False, "motivo": "respaldo atrasado: el mercado ya cerró"}
        # respaldo de GitHub: solo trabaja si el reloj de Cloudflare no corrió rondas en los últimos 12 minutos
        est = almacen.get("ui/estado") or {}
        if est.get("fecha") == hoy.isoformat() and est.get("hora"):
            hh, mm = (int(x) for x in est["hora"].split(":")[:2])
            if minuto_dia - (hh * 60 + mm) < 12:
                return {"corrio": False, "motivo": "respaldo: el reloj de Cloudflare está funcionando"}
    if not simular and not forzar:
        ultima = {}  # (antes: ronda/ultima; ya no hay rondas duplicadas y ahorraba una escritura por ronda)
        if ultima.get("ts") and ya.timestamp() - ultima["ts"] < 170:
            return {"corrio": False, "motivo": "ya corrió una ronda hace menos de 3 minutos"}
    if not simular:
        pass

    iol = None
    if not simular:
        from .datos.iol import IOL
        iol = IOL(consumo, almacen=almacen)
    cache = CacheHistorico(almacen, iol)
    try:  # 15/12: el auditor usa las colas (valores extremos) con estas velas
        from .agentes import auditor as _aud0
        _aud0.FUENTE_VELAS = cache.velas
    except Exception:
        pass
    try:  # 17/12: el termómetro de opciones de la última ronda de hoy lo usan Riesgo, Colas y el Jefe
        from .agentes import termometro_opciones as _to0
        _to0.cargar((almacen.get("opciones/estado") or {}).get("termometro"), hoy)
    except Exception as ex:
        print(f"[termometro] {ex}")
    reg = Registro(almacen)
    reg.vencer_pendientes(hoy)  # lo de días anteriores que no decidiste ya no pide decisión
    estado_ui = almacen.get("ui/estado") or {}
    from .nucleo.almacen import AlmacenDelDia
    dia = dict(estado_ui.get("dia") or {}) if (estado_ui.get("dia") or {}).get("fecha") == hoy.isoformat() else {"fecha": hoy.isoformat()}
    almacen = AlmacenDelDia(almacen, dia)
    lista = almacen.get("usuario/lista") or []
    cartera = almacen.get("usuario/cartera") or []
    params = almacen.get("params/agentes") or {}
    rp_ayer = (almacen.get("ref/riesgo_pais_cierre") or {}).get("valor")

    paneles = cargar_paneles(iol, consumo, almacen, simular, respaldo=True)
    if not any(paneles.values()):
        consumo.guardar()
        return {"corrio": False, "motivo": "sin datos de paneles"}

    ctx = Contexto(fecha=hoy, hora=ya.strftime("%H:%M"), paneles=paneles,
                   dolares={} if simular else gratis.dolares(),
                   riesgo_pais={} if simular else gratis.riesgo_pais(), riesgo_pais_ayer=rp_ayer,
                   reservas={} if simular else gratis.bcra_reservas(),
                   noticias=[] if simular else gratis.noticias(),
                   cache=cache, lista=lista, cartera=cartera, params=params, eventos=_eventos() + ((almacen.get("eventos/eeuu") or {}).get("eventos") or []))
    if simular:
        fx = json.loads((RAIZ / "tests" / "fixtures" / "contexto.json").read_text(encoding="utf-8"))
        ctx.dolares, ctx.riesgo_pais, ctx.riesgo_pais_ayer = fx["dolares"], fx["riesgo_pais"], fx["riesgo_pais_ayer"]

    if not ctx.riesgo_pais.get("valor"):  # 22/12: el tope de bancos y soberanos no se apaga porque falte el dato
        try:
            ctx.extra["riesgo_pais_guardado"] = faltantes.riesgo_pais_guardado(almacen, hoy)
        except Exception as ex:
            print(f"[riesgo país] guardado: {ex}")
        print(f"[riesgo país] no llegó el de hoy; para el tope se usa {ctx.extra.get('riesgo_pais_guardado')}")

    ctx.extra["ons_usuario"] = almacen.get("usuario/ons") or {}
    ctx.extra["licitaciones"] = almacen.get("licitaciones/ultimo") or {}
    abiertas = [p["ticker"] for p in reg.abiertas()]
    # pedidos de la hoja "Debate" de la web (se procesan una vez; máx. 3 por ronda)
    pedido_deb = (almacen.get("ui/pedido_debate") or {}) if not simular else {}
    pedidos = [tk for tk in (pedido_deb.get("tickers") or []) if ctx.titulo(tk)][:3]
    foco = list(dict.fromkeys(pedidos + ctx.tickers_lista() + abiertas))
    if iol is not None:
        refrescar_puntas(ctx, iol, consumo, foco)

    ia = IA()
    # --- analistas por reglas ---
    senales: list[Senal] = []
    senales += analistas.macro_dolar(ctx)
    # --- Economista: régimen macro (riesgo país, dólar, brecha, tasa real) que guía al resto ---
    try:
        series_m = {} if simular else _series_macro(almacen, hoy)
        fx = economista.foto(series_m, hoy, ctx.riesgo_pais.get("valor"), ctx.extra.get("ccl_al30"), ctx.extra.get("caucion_tna"))
        ctx.extra["regimen"] = economista.regimen(fx)
        activa, motivo = economista.ensenanza_activa(almacen.get("ranking/ensenanza") or {})
        ctx.extra["regimen"].update(ensenanza_activa=activa, ensenanza_motivo=motivo)
    except Exception as ex:
        print(f"[economista] {ex}")
    # --- Estratega de Wall Street (CEDEARs): clima de EE.UU. con los datos que guarda el cierre ---
    ws_datos = {} if simular else (almacen.get("wallstreet/datos") or {})
    if ws_datos.get("indices"):
        try:
            cl = wallstreet.clima(ws_datos["indices"], hoy.isoformat())
            activa, motivo = wallstreet.ensenanza_activa(almacen.get("ranking/ensenanza_ws") or {})
            cl.update(ensenanza_activa=activa, ensenanza_motivo=motivo, datos_al=ws_datos.get("fecha"))
            if activa == "contrario":  # la lección que respaldan los datos reemplaza a la del manual
                cl["ensena"] = [x for x in cl["ensena"] if not x.startswith("Wall Street en modo")]
                if cl["riesgo"] <= -0.4:
                    cl["ensena"].insert(0, "Hay miedo en Wall Street: en 5 años, comprar CEDEARs con este clima rindió más que con clima comprador. Buen momento para comprar, con tamaño prudente.")
                elif cl["riesgo"] >= 0.5:
                    cl["ensena"].insert(0, "Clima comprador en Wall Street: en 5 años, comprar CEDEARs con este clima rindió menos que comprar con miedo. Ser selectivo: solo lo que tenga tendencia y momentum.")
            ctx.extra["wallstreet"] = cl
        except Exception as ex:
            print(f"[wallstreet] {ex}")
    senales += analistas.acciones(ctx)
    senales += analistas.cedears(ctx)
    senales += analistas.ons(ctx)
    senales += analistas.soberanos(ctx)
    senales += analistas.pesos_tasas(ctx)
    senales += con_ia.noticias(ctx, ia, almacen)
    cal = almacen.get("calificadoras/ultimo") or {}
    if cal.get("fecha") == hoy.isoformat():
        senales += con_ia.senales_calificadoras(ctx, cal)

    # agentes nuevos (usan el historial guardado y el panel de la ronda: no gastan IOL)
    senales += analistas.fuerza_relativa(ctx)
    senales += analistas.volumen_flujo(ctx)

    # Cazador de ganadores (Wall Street): solo votan las estrategias que le ganaron al promedio en 5 años
    if not simular:
        try:
            from .agentes import ganadores as _gan
            lg = almacen.get("ganadores/lista") or {}
            pg = almacen.get("ganadores/prueba") or {}
            ctx.extra["ganadores"] = {"fecha": lg.get("fecha"), "lista": lg.get("lista") or [],
                                      "prueba": {k: {"nombre": v["nombre"], "activa": v["activa"], "plazo": v["plazo"],
                                                     **((v.get("horizontes") or {}).get(str(v["plazo"])) or (v.get("horizontes") or {}).get(v["plazo"]) or {})}
                                                 for k, v in (pg.get("estrategias") or {}).items()},
                                      "base": pg.get("base")}
            senales += _gan.senales(lg.get("lista") or [], pg, lambda tk: ctx.titulo(tk) is not None)
        except Exception as ex:
            print(f"[ganadores] {ex}")
        try:  # herramientas profesionales: consenso de analistas, compras de insiders, sectores líderes
            from .agentes import profesionales as _pro
            lp = almacen.get("profesionales/lista") or {}
            pp = almacen.get("profesionales/prueba") or {}
            ctx.extra["profesionales"] = {"fecha": lp.get("fecha"), "lista": lp.get("lista") or {}, "lideres": lp.get("lideres") or [],
                                          "sectores_3m": lp.get("sectores_3m") or {}, "nombres": lp.get("nombres") or {},
                                          "prueba": {k: {"nombre": v["nombre"], "activa": _pro.vota(pp["herramientas"], k), "plazo": v["plazo"],
                                                         **((v.get("horizontes") or {}).get(str(v["plazo"])) or {})}
                                                     for k, v in (pp.get("herramientas") or {}).items()}}
            senales += _pro.senales(lp.get("lista") or {}, pp, lambda tk: ctx.titulo(tk) is not None)
        except Exception as ex:
            print(f"[profesionales] {ex}")
    # El Ministro: la política económica (reservas, tasa real, dólar, deuda) que mueve bonos, bancos y pesos
    senales += _senales_ministro(ctx, almacen, hoy, simular)
    # Corresponsal: el mundo y las empresas (guerra en el Golfo, Fed, aranceles, rumores, nuevos desarrollos...)
    senales += _senales_mundo(ctx, almacen, hoy, ya.hour * 60 + ya.minute, cada30, simular)

    # candidatos: lo que alguien marcó + Mi lista; con carga de historial una sola vez por ticker
    marcados = [s.ticker for s in senales if s.direccion != 0 and ctx.titulo(s.ticker)]
    # --- Radar: todo lo anormal del mercado entra al análisis de TODOS los analistas en esta ronda ---
    alertas_radar = [] if simular else _radar_detectar(ctx, almacen, hoy, ya)
    alertas_radar += [a for a in ctx.extra.get("mundo_alertas") or [] if a["ticker"] not in {x["ticker"] for x in alertas_radar}]
    radar_tks = [a["ticker"] for a in alertas_radar if a["grupo"] != "macro" and ctx.titulo(a["ticker"])][:15]
    candidatos = list(dict.fromkeys(foco + radar_tks + marcados))
    # cargas iniciales de historial: máx. 2 por ronda y 15 por día (cuida el cupo de IOL);
    # primero Mi lista y posiciones abiertas, después lo que marcaron los agentes
    clave_cargas = f"cache/cargas/{hoy.isoformat()}"
    cargas_hoy = int(almacen.get(clave_cargas) or 0)
    restantes_hist = min(2, max(0, 15 - cargas_hoy))
    for tk in candidatos:
        if restantes_hist <= 0:
            break
        if not cache.velas(tk):
            cache.asegurar(tk, 1, None if simular else ctx.titulo(tk))
            restantes_hist -= 1
            cargas_hoy += 1
    almacen.put(clave_cargas, cargas_hoy)
    senales += analistas.tecnico(ctx, candidatos)
    senales += analistas.historiador(ctx, candidatos)

    if ctx.extra.get("regimen"):
        senales += economista.senales(ctx, ctx.extra["regimen"], candidatos)
    senales += anticipo.senales_atraso(ctx.extra.get("anticipos") or [])
    # los tres anticipadores (CEDEARs, Argentina y Mundo): cada uno vota solo si pasó su examen con la historia
    from .agentes import anticipadores as _antic
    fr_debil = {s.ticker for s in senales if s.agente == "fuerza_relativa" and s.direccion < 0 and s.fuerza >= 0.8}
    listas_ant = {}
    for ag_, (clave_, _nom) in _antic.AGENTES.items():
        listas_ant[ag_] = {} if simular else (almacen.get(clave_) or {})
        # Reunión del 22/10: los marcados que además estaban entre los más débiles (Fuerza relativa) siguieron cayendo
        senales += _antic.senales(ag_, listas_ant[ag_], lambda tk: ctx.titulo(tk) is not None, fr_debil)
        for x in listas_ant[ag_].get("lista") or []:
            x["fr_contra"] = x["ticker"] in fr_debil
    # cada idea de los anticipadores con su plan: entrada, stop, objetivo (+5%, lo que se probó), plazo y prioridad
    from .agentes.seguimiento_cartera import sumar_ruedas as _sr
    for ag_, l_ in listas_ant.items():
        items = l_.get("lista") or []
        for x in items:
            try:
                t_ = ctx.titulo(x["ticker"]) or {}
                precio_ = t_.get("ultimo")
                if precio_:
                    vs_ = ctx.cache.velas(x["ticker"]) if ctx.cache else []
                    atr_ = (calc.atr(vs_) or precio_ * 0.03) if len(vs_) >= 15 else precio_ * 0.03
                    # comprar hasta: el precio de ahora con 1% de margen; si hoy ya subió fuerte, un poco abajo (no perseguir)
                    hasta_ = precio_ * (0.995 if (t_.get("variacion") or 0) >= 2.5 else 1.01)
                    # stop: 1,5 veces lo que se mueve normalmente en un día, entre 4% y 10% (para una idea de 5 ruedas)
                    h_, m_ = int(l_.get("horizonte") or 5), float(l_.get("meta") or 5.0)
                    # más plazo, más aire: 1,5 ATR (4-10%) a una semana; 2,5 ATR (6-12%) a 20 ruedas
                    k_, lo_, hi_ = (1.5, 0.04, 0.10) if h_ <= 5 else (2.5, 0.06, 0.12)
                    dist_ = min(hi_, max(lo_, k_ * atr_ / precio_))
                    x["plan"] = {"entrada": round(hasta_, 2), "precio": precio_, "objetivo": round(precio_ * (1 + m_ / 100), 2), "objetivo_pct": m_,
                                 "stop": round(precio_ * (1 - dist_), 2), "stop_pct": round(-dist_ * 100, 1)}
                base_f = date.fromisoformat(l_.get("fecha") or hoy.isoformat())
                x["vence"] = _sr(base_f, int(l_.get("horizonte") or 5)).isoformat()  # el plazo que se probó
                x["corto"] = int(l_.get("horizonte") or 5) < riesgo.MIN_RUEDAS_PROPUESTA
                # Reglas de la mesa (02/11): el plan de un anticipador también pasa la revisión de entrada
                if x.get("plan") and precio_:
                    from .agentes import ficha_frio as _ff2
                    from .agentes import fundamentos as _fu2
                    f_ = _ff2.ficha(vs_, precio_, x["plan"], None, [], t_.get("grupo"), fundamentos=_fu2.de(almacen, x["ticker"]))
                    if f_:
                        x["ficha_txt"] = _ff2.texto(f_)
                        if f_.get("veredicto") == "cara":
                            x["entrada_cara"] = True
                            x["plan"]["entrada_razonable"] = f_.get("entrada_mejor")
            except Exception as ex:
                print(f"[plan anticipador] {x.get('ticker')}: {ex}")
        orden = sorted(items, key=lambda y: -(y.get("prob") or 0) * (0.5 if y.get("fr_contra") else 1))
        for k_, x in enumerate(orden, 1):
            x["prioridad"] = k_
    lista_ant = listas_ant["anticipador"]
    ctx.extra["anticipo_lista"] = lista_ant
    ctx.extra["anticipo_listas"] = {k: v for k, v in listas_ant.items() if k != "anticipador" and v.get("activo")}
    # los que todavía no aprobaron el examen: sus ideas se anotan igual en la libreta (en observación, sin votar ni mostrarse
    # en Hoy) para medir si en la vida real funcionan
    ctx.extra["anticipo_listas_obs"] = {k: v for k, v in listas_ant.items() if k != "anticipador" and not v.get("activo") and v.get("lista")}
    senales += _senales_ws(ctx, ws_datos, candidatos + [t for t in ctx.tickers_lista()])
    senales += _senales_cripto(ctx, almacen, reg, senales, candidatos + ctx.tickers_lista() + cripto.CEDEARS_CRIPTO, simular)
    senales += _senales_adr(ctx, almacen, hoy, ya, simular)
    senales += _senales_panico(ctx, almacen, ws_datos, simular)
    por_ticker: dict[str, list[Senal]] = {}
    for s in senales:
        por_ticker.setdefault(s.ticker, []).append(s)
    puntajes = {tk: puntaje_ticker(ss, reg, ctx) for tk, ss in por_ticker.items() if ctx.titulo(tk)}
    preseleccion = [tk for tk, p in sorted(puntajes.items(), key=lambda x: -x[1]) if p >= 0.6][:8]
    preseleccion += [tk for tk in ctx.tickers_lista() if tk not in preseleccion and puntajes.get(tk, 0) > 0]
    preseleccion += [tk for tk in pedidos if tk not in preseleccion]

    # --- hechos del emisor (solo preseleccionados, 1 búsqueda por emisor por día) ---
    hechos = [] if simular else con_ia.hechos_emisor(ctx, ia, preseleccion, almacen)
    senales += hechos
    # --- Corresponsal en el debate: noticias de cada papel que se debate (incluye la lista del Anticipador) ---
    lista_anticip = [x["ticker"] for x in (ctx.extra.get("anticipo_lista") or {}).get("lista") or []][:10]
    lista_anticip += [x["ticker"] for l_ in (ctx.extra.get("anticipo_listas") or {}).values() for x in (l_.get("lista") or [])[:5]]
    tks_notis = list(dict.fromkeys(pedidos + ctx.tickers_lista() + preseleccion + lista_anticip))
    ya_mundo = {s.ticker for s in senales if s.agente == "mundo"}
    for s in _noticias_papeles(ctx, almacen, hoy, tks_notis, simular):
        if s.ticker in ya_mundo and s.direccion == 0:
            continue  # ya opinó por un tema del mundo: el "sin novedades" no agrega
        senales.append(s)
        por_ticker.setdefault(s.ticker, []).append(s)
    vetos = {s.ticker for s in hechos if s.veto}
    # el Ministro frena compras de bonos cuando una regla PROBADA de política económica dice que vienen mal
    vetos |= {s.ticker for s in senales if s.agente == "ministro" and s.direccion < 0 and (s.datos or {}).get("probada")
              and (ctx.titulo(s.ticker) or {}).get("grupo") in MINISTRO_DOMINIO}

    # --- Riesgo ---
    propuestas_hoy = reg.de_hoy(hoy)
    estado = {"abiertas": reg.abiertas(), "propuestas_hoy": propuestas_hoy,
              "perdida_dia_r": reg.resultado_periodo(hoy.isoformat()),
              "perdida_semana_r": reg.resultado_periodo(date.fromordinal(hoy.toordinal() - hoy.weekday()).isoformat()),
              "tomados": riesgo.tomados(reg.propuestas, cartera, hoy)}
    # 27/12: lo rechazado o vencido hace más de 20 días se puede volver a mirar (antes quedaba afuera hasta que venciera el plan de 3 meses)
    desde_ = date.fromordinal(hoy.toordinal() - riesgo.DIAS_TOMADA).isoformat()
    ya_propuestos = {p["ticker"] for p in propuestas_hoy} | {p["ticker"] for p in reg.abiertas()
                                                             if p.get("decision") in ("aprobada", "pendiente") or str(p.get("fecha") or "") >= desde_}

    # --- oportunidades de corto y mediano (ANTES del Jefe, para que sus señales cuenten en la decisión;
    #     lección del 20/10: TXAR apareció como oportunidad a 690,5 y el Jefe recién lo vio a 715) ---
    ops = oportunidades.detectar(ctx, estado, vetos)
    sen_ops = oportunidades.como_senales(ops)
    # que el Técnico y el Historiador también opinen sobre cada oportunidad (usan el historial guardado, sin IOL)
    extra_tk = [tk for tk in dict.fromkeys(o["ticker"] for l in ops.values() for o in l) if tk not in candidatos]
    sen_extra = analistas.tecnico(ctx, extra_tk) + analistas.historiador(ctx, extra_tk) if extra_tk else []
    if extra_tk and ctx.extra.get("regimen"):
        sen_extra += economista.senales(ctx, ctx.extra["regimen"], extra_tk)
    sen_extra += _senales_ws(ctx, ws_datos, extra_tk)
    senales += sen_ops + sen_extra
    nuevos_pre = []
    for s_ in sen_ops + sen_extra:
        por_ticker.setdefault(s_.ticker, []).append(s_)
    ops = oportunidades.filtrar_por_mesa(ops, por_ticker, vetos, reg.peso)
    ops = oportunidades.revisar_precio(ctx, almacen, ops, por_ticker)  # 18/12: ¿precio razonable? ¿vale la pena?
    aprobadas_tk = {o["ticker"] for l in ops.values() for o in l if o["mesa"]["aprobada"]}
    for tk in {s_.ticker for s_ in sen_ops} & aprobadas_tk:  # solo las que el comité confirma llegan al Jefe
        if ctx.titulo(tk):
            puntajes[tk] = puntaje_ticker(por_ticker[tk], reg, ctx)
            if puntajes[tk] >= 0.6 and tk not in preseleccion:
                preseleccion.append(tk)
                nuevos_pre.append(tk)
    if nuevos_pre and not simular:
        hechos2 = con_ia.hechos_emisor(ctx, ia, nuevos_pre, almacen)
        senales += hechos2
        vetos |= {s_.ticker for s_ in hechos2 if s_.veto}
    evaluados = []
    from .agentes import comite as _com_hist
    for tk in preseleccion:
        if tk in ya_propuestos:
            continue
        sh = [s for s in por_ticker.get(tk, [])]
        # el plazo lo marca el agente que más empuja la idea (cada estrategia gana en su plazo)
        aportes = [(s.direccion * s.fuerza * reg.peso(s.agente, s.fuerza), s.agente) for s in sh if s.direccion > 0]
        # 29/10: solo propuestas de 2 semanas o más (comprar y vender en la semana deja poco después de comisiones).
        # La idea la tiene que empujar un analista que trabaja a ese plazo; los de corto plazo solo confirman.
        # 02/11 (Clau): manda el análisis probado con la historia. El Comprador de pánico, el Economista y el Corresponsal
        # no pueden proponer una compra solos: solo confirman la idea de un analista que pasó el examen con la historia.
        # 26/12 (Clau): en CEDEARs el Técnico y el Historiador tampoco proponen solos (perdieron en la prueba con 10 años)
        largos = [a_ for a_ in aportes if riesgo.plazo_de(a_[1]) >= riesgo.MIN_RUEDAS_PROPUESTA
                  and _com_hist.puede_proponer(a_[1], (ctx.titulo(tk) or {}).get("grupo"))]
        if not largos:
            continue
        principal = max(largos)[1]
        ruedas = riesgo.plazo_de_idea(principal, sh)  # 30/12: el Cazador usa el plazo que probó (20 o 60)
        plan = riesgo.armar_plan(ctx, tk, ruedas)
        if not plan:
            continue
        r = riesgo.evaluar(ctx, plan, estado, vetos)
        plan.tamano_r = r["tamano_r"]
        hist = next((s.datos for s in sh if s.agente == "historiador"), None)
        evaluados.append({"id": hashlib.sha1(f"{hoy}{tk}{ctx.hora}".encode()).hexdigest()[:10], "ticker": tk,
                          "sector": sector(tk), "puntaje": puntajes.get(tk, puntaje_ticker(sh, reg, ctx)), "plan": plan.dict(), "riesgo": r,
                          "senales": [s.dict() for s in sh], "historiador": hist,
                          "principal": principal, "ruedas": ruedas})

    cupo = config()["riesgo"]["max_propuestas_dia"] - len(propuestas_hoy)
    # lo que el Jefe ya descartó hoy no se vuelve a debatir salvo que el puntaje haya subido
    descartes = almacen.get(f"jefe/descartes/{hoy.isoformat()}") or {}
    aprobados = [e for e in evaluados if e["riesgo"]["ok"] and e["puntaje"] > descartes.get(e["ticker"], -9)]
    if cupo <= 0:
        aprobados = []
    for e in aprobados[: config()["ia"]["max_candidatos_debate"]]:
        e["debate"] = con_ia.debate(ia, {"ticker": e["ticker"], "plan": e["plan"], "senales": e["senales"],
                                         "hechos": ctx.hechos.get(e["ticker"]), "clima": ctx.extra.get("clima_estado")})
    contexto_txt = (f"Clima {ctx.extra.get('clima_estado')}, riesgo país {ctx.riesgo_pais.get('valor')} "
                    f"(ayer {ctx.riesgo_pais_ayer}), MEP {ctx.extra.get('mep_al30')}, CCL {ctx.extra.get('ccl_al30')}")
    try:  # 17/12: el Jefe también ve el termómetro de opciones
        from .agentes import termometro_opciones as _to1
        if _to1.texto_corto():
            contexto_txt += ". " + _to1.texto_corto()
    except Exception:
        pass
    exposicion = None
    try:  # 23/12 (Clau): cuánto de lo invertido está en acciones argentinas. Informa: no vota, no frena, no cambia cantidades
        from .agentes import exposicion as _expo
        exposicion = _expo.calcular(ctx, cartera, {} if simular else (almacen.get("ui/panel") or {}).get("titulos"))
        if exposicion:
            contexto_txt += ". " + _expo.texto(exposicion) + " Entre dos ideas parecidas, preferí la que no suma más Argentina; no descartes una por esto."
    except Exception as ex:
        print(f"[exposición] {type(ex).__name__}")  # sin detalle: los logs son públicos
    debatidos = [e for e in aprobados if "debate" in e]
    # Jefe que aprendió combinaciones: probabilidad de ganar más que la comisión a 20 ruedas
    modelo = almacen.get("jefe/modelo") or {}
    if modelo.get("activo") and debatidos:
        try:
            ws_i = (ws_datos.get("indices") or {}) if not simular else {}
            btc_s = (almacen.get("cripto/datos") or {}).get("btc") if not simular else None
            rp_s = ((almacen.get("macro/series") or {}).get("series") or {}).get("riesgo_pais")
            cx = combinador.contexto(hoy.isoformat(), btc_s, ws_i.get("^VIX"), rp_s)
            for e in debatidos:
                sen = {}
                for s_ in e["senales"]:
                    if s_.get("direccion") and abs(s_["direccion"] * s_["fuerza"]) > abs(sen.get(s_["agente"], 0)):
                        sen[s_["agente"]] = s_["direccion"] * s_["fuerza"]
                e["prob_modelo"] = combinador.probabilidad(modelo, sen, cx)
            # ya no filtra: es un voto más en el Comité (lo que aprendió de combinaciones parecidas en la historia)
            for e in debatidos:
                pm = e.get("prob_modelo")
                if pm is not None:
                    a_fav = pm >= modelo.get("umbral", 0.5)
                    e["senales"].append({"agente": "combinaciones", "ticker": e["ticker"], "direccion": 1 if a_fav else -1, "fuerza": 0.5,
                                         "texto": f"En la historia, combinaciones de analistas parecidas ganaron más que la comisión a 20 ruedas "
                                                  f"el {pm * 100:.0f}% de las veces ({'a favor' if a_fav else 'no alcanza'})."})
        except Exception as ex:
            print(f"[jefe-modelo] {ex}")
    # protecciones automáticas: frenos fijos que el Jefe no puede discutir (racha de stops, mala semana); la penitencia solo avisa
    prot = {}
    try:
        from .nucleo import protecciones as _prot
        prot = _prot.evaluar(reg.propuestas, hoy)
        for e in debatidos:  # 27/12: antes quedaba afuera 7 días; la historia no mostró que sirva, así que va como aviso en la propuesta
            if e["ticker"] in prot["penitencia"]:
                e["aviso_racha"] = prot["penitencia"][e["ticker"]]["motivo"]
        if prot["pausa"]:
            # 13/11: Clau no quiere que la mala racha frene las propuestas. Se propone igual, con la MITAD del tamaño.
            prot["mitad"] = True
            prot["pausa"] = False
            prot["motivos"] = [m + " Por decisión de Clau no se frena: se propone con la mitad del tamaño." for m in prot["motivos"]]
    except Exception as ex:
        print(f"[protecciones] {ex}")
    # 21/12: ratios entre pares con bandas (ALUA/TXAR, GD30/AL30, AL30/AL30D...): dato para Comité, debate y dólar MEP
    try:
        from .agentes import ratios as _ratios
        ctx.extra["ratios"] = _ratios.calcular(cache.velas, lambda tk_: (ctx.titulo(tk_) or {}).get("ultimo"), hoy.isoformat())
    except Exception as ex:
        print(f"[ratios] {ex}")
    # el Comité: votan los analistas, cada uno con el peso de lo que acertó de verdad (reemplaza al Jefe)
    comite_estado = {}
    try:
        from .agentes import comite as _com
        pesos_v = _com.pesos_vivos([] if simular else (almacen.get("pronosticos/libreta") or []),
                                   {} if simular else (almacen.get("ranking/stats") or {}), hoy)
        # el gráfico de cada candidato (para el filtro de acciones argentinas que siguen cayendo)
        from .agentes.estructura import leer as _leer_est
        for e_ in debatidos:
            try:
                t_ = ctx.titulo(e_["ticker"]) or {}
                e_["estructura"] = _leer_est(ctx.cache.velas(e_["ticker"]) if ctx.cache else [], t_.get("ultimo"), t_.get("grupo"))
                e_["grupo"] = t_.get("grupo")
                if ctx.extra.get("ratios"):
                    e_["ratios"] = _ratios.dato(ctx.extra["ratios"], e_["ticker"])
            except Exception:
                pass
        # 13/11: se revisan TODOS los aprobados en frío; el cupo del día cuenta solo los que pasan (antes KO y ERIC quedaban sin revisar)
        elegidos, acta = _com.decidir(debatidos, pesos_v, max(cupo, 0) and 12)
        previo_c = {} if simular else (almacen.get("ui/estado") or {}).get("comite") or {}
        actas = [a for a in (previo_c.get("acta") or []) if previo_c.get("fecha") == hoy.isoformat() and a["ticker"] not in {x["ticker"] for x in acta}]
        comite_estado = {"fecha": hoy.isoformat(), "hora": ctx.hora, "pesos": pesos_v, "acta": (acta + actas)[:20]}
        # historial por día (lo de hoy pisa lo de hoy): para entrar por fecha y ver qué se votó
        hist_c = {k: v for k, v in (previo_c.get("historial") or {}).items() if k != hoy.isoformat()}
        if comite_estado["acta"]:
            hist_c[hoy.isoformat()] = [{**{k: a[k] for k in ("ticker", "aprobada", "favor", "contra", "motivo", "ruedas")},
                                        "votos": a["votos"][:5]} for a in comite_estado["acta"]]
        comite_estado["historial"] = dict(sorted(hist_c.items())[-15:])
    except Exception as ex:
        print(f"[comite] {ex}")
        try:
            pesos_j = pesos_v
        except NameError:
            pesos_j = {}
        elegidos = con_ia.jefe(ia, debatidos, cupo, contexto_txt, pesos_j)
    ids_elegidos = {e["id"] for e in elegidos}
    for e in debatidos:
        if e["id"] not in ids_elegidos:
            descartes[e["ticker"]] = e["puntaje"]
    if debatidos:
        almacen.put(f"jefe/descartes/{hoy.isoformat()}", descartes)

    # --- expedientes para la hoja Debate (analistas a favor/en contra + opinión del supervisor) ---
    try:
        por_tk: dict[str, list[dict]] = {}
        for s in senales:
            por_tk.setdefault(s.ticker, []).append(s.dict())
        ev_por = {e["ticker"]: e for e in evaluados}
        el_por = {e["ticker"]: e for e in elegidos}
        for e in evaluados:
            if e["ticker"] in pedidos and "debate" not in e:
                e["debate"] = con_ia.debate(ia, {"ticker": e["ticker"], "plan": e["plan"], "senales": e["senales"],
                                                 "hechos": ctx.hechos.get(e["ticker"]), "clima": ctx.extra.get("clima_estado")})
        tks = list(dict.fromkeys(pedidos + preseleccion + ctx.tickers_lista() + list(ya_propuestos) + lista_anticip))
        previos_deb = almacen.get("ui/debates") or {}
        nuevos_deb = {tk: supervisor.expediente(tk, ctx, por_tk.get(tk, []), puntajes.get(tk, 0.0), ev_por.get(tk),
                                                el_por.get(tk), ctx.hora) for tk in tks if ctx.titulo(tk)}
        viejos = {k: v for k, v in previos_deb.items() if k not in nuevos_deb and v.get("fecha") == hoy.isoformat()}
        if cada30 or pedidos or not previos_deb:
            almacen.put("ui/debates", {**dict(list(viejos.items())[:40]), **nuevos_deb})
        if pedidos:
            resto = [t for t in (pedido_deb.get("tickers") or []) if t not in pedidos and ctx.titulo(t)]
            almacen.put("ui/pedido_debate", {"tickers": resto})
    except Exception as ex:  # el debate nunca frena la ronda
        print(f"[debate] {ex}")

    cap = {**config()["capital"], **{k: v for k, v in (almacen.get("usuario/capital") or {}).items() if v}}
    un_r = float(cap.get("monto_ars", 0)) * float(cap.get("riesgo_pct", cap.get("riesgo_por_operacion_pct", 1))) / 100
    nuevas = []
    from .agentes import ficha_frio as _ff, fundamentos as _fu
    for e in elegidos:
        if len(nuevas) >= max(cupo, 0):
            break  # cupo del día cubierto con propuestas que pasaron la revisión en frío
        pl = e["plan"]
        try:  # 02/11: la ficha en frío va con la propuesta, ANTES de que decidas
            t_ = ctx.titulo(e["ticker"]) or {}
            e["ficha_frio"] = _ff.ficha(ctx.cache.velas(e["ticker"]) if ctx.cache else [], t_.get("ultimo") or pl["entrada"], pl,
                                        e.get("estructura"), (e.get("comite") or {}).get("votos") or [], t_.get("grupo"),
                                        f"clima {ctx.extra.get('clima_estado')}, riesgo país {ctx.riesgo_pais.get('valor')}"
                                        + (f" (ayer {ctx.riesgo_pais_ayer})" if ctx.riesgo_pais_ayer else ""),
                                        [{"dir": s_.get("direccion"), "texto": s_.get("texto"), "agente": s_.get("agente")} for s_ in e.get("senales") or []
                                         if s_.get("agente") in ("hechos_emisor", "calificadoras") or (s_.get("agente") == "mundo" and str(s_.get("texto", "")).startswith("Noticias de"))],
                                        t_.get("variacion"), _fu.de(almacen, e["ticker"]))
            e["ficha_txt"] = _ff.texto(e["ficha_frio"])
        except Exception as ex_:
            print(f"[ficha en frío] {e['ticker']}: {ex_}")
        # 13/11: el acta del Comité guarda qué dijo la revisión en frío, para que la app muestre solo lo que pasó todo
        ff_ = e.get("ficha_frio") or {}
        for a_ in (comite_estado.get("acta") or []) + ((comite_estado.get("historial") or {}).get(hoy.isoformat()) or []):
            if a_.get("ticker") == e["ticker"]:
                a_["frio"] = ff_.get("veredicto") or "sin datos"
                a_["frio_motivo"] = _ff.motivo_corto(ff_, pl.get("entrada"), (ctx.titulo(e["ticker"]) or {}).get("ultimo"))[:400]  # 24/11: con precio de entrada y precio razonable
                a_["propuesta"] = ff_.get("veredicto") == "acompañan"
        e["frio_corto"] = _ff.motivo_corto(e.get("ficha_frio"), pl.get("entrada"), (ctx.titulo(e["ticker"]) or {}).get("ultimo"))
        if (e.get("ficha_frio") or {}).get("veredicto") != "acompañan":  # 04/11: solo pasa si TODOS los números acompañan (antes pasaba con 1 en contra)
            print(f"[ficha en frío] {e['ticker']} no se propone: {e['ficha_txt']}")
            continue  # si los números en frío no acompañan, no llega a vos
        riesgo_unit = pl["entrada"] - pl["stop"]
        cantidad = int(un_r * pl["tamano_r"] / riesgo_unit) if riesgo_unit > 0 and un_r else None
        mitad = bool(prot.get("mitad"))
        if mitad and cantidad:
            cantidad = max(1, cantidad // 2)  # mala racha: se compra la mitad
        tope_txt = None
        try:  # 23/12: el tope por posición también para el Comité (con un stop cercano la cantidad se iba de tamaño)
            from .agentes import tamano as _tam
            cantidad, tope_txt = _tam.tope_cantidad(ctx, e["ticker"], cantidad, pl["entrada"], cap)
        except Exception as ex:
            print(f"[tope por posición] {e['ticker']}: {ex}")
            tope_txt = "No se pudo controlar el tope por posición: revisá la cantidad."
        t_ = ctx.titulo(e["ticker"]) or {}  # 19/11: precio al proponer, para mostrar cuánto tiene que bajar hasta el límite
        try:  # 20/11: lo que dicen los libros probados también en las propuestas del Comité
            from .agentes.biblioteca import revision_libros as _rl
            e["libros"] = _rl(almacen, e["ticker"], t_.get("grupo"))
        except Exception:
            pass
        nuevas.append({**e, "fecha": hoy.isoformat(), "hora": ctx.hora, "decision": "pendiente", "precio_al_proponer": t_.get("ultimo"),
                       "cantidad_sugerida": cantidad, "tamano_mitad": mitad, "tope_posicion": tope_txt, "seguimiento": {"estado": "pendiente"}})
    # 20/11: línea de posiciones de 1 a 12 meses (rebote en dólares, Graham), con su propia prueba; no pasan por el
    # Comité de corto plazo. Se miden solas en la simulación.
    if not simular and (almacen.get("avisos/cartera_hoy") or "") == hoy.isoformat():  # 20/11: después de revisar tu cartera
        try:
            from .agentes import posiciones as _pos
            nuevas += _pos.proponer(ctx, almacen, hoy, cartera or [], reg.propuestas, un_r, ctx.hora,
                                    max_monto=float(cap.get("monto_ars", 0)) * float(cap.get("tope_posicion_pct", 10)) / 100 or None,
                                    noticias_de=lambda tks: _noticias_papeles(ctx, almacen, hoy, tks, simular), vetos=vetos)
        except Exception as ex:
            print(f"[posiciones] {ex}")
    nuevas = faltantes.sin_compras_de_respaldo(nuevas, ctx.titulo)
    try:  # 22/12 (Clau): si un CEDEAR se paga con prima contra el CCL del resto, el límite baja al precio arbitrado
        from .agentes import arbitraje as _arb
        nuevas = [_arb.ajustar(ctx, e) for e in nuevas]
    except Exception as ex:
        print(f"[arbitraje] {ex}")
    try:  # 23/12: tu orden contra lo que opera el papel en un día típico (avisa, no frena)
        from .agentes import tamano as _tam
        nuevas = [_tam.anotar(ctx, e, hoy.isoformat()) for e in nuevas]
    except Exception as ex:
        print(f"[liquidez] {ex}")
    try:  # 20/11 (Clau): cada propuesta con su ganancia esperada por mes, para ordenarlas 1º, 2º, 3º
        from .agentes.ranking import puntaje as _pje
        for e in nuevas:
            e["ranking"] = _pje(e)
        nuevas.sort(key=lambda e: -((e.get("ranking") or {}).get("ganancia_mes_pct") or -99))
    except Exception as ex:
        print(f"[ranking] {ex}")
    # 11/12 (Clau: "poné un auditor que esté controlando al supervisor por alguna regla que se le pase"): toda propuesta,
    # del Comité o de la línea de posiciones, vuelve a pasar por TODAS las reglas juntas antes de llegarte.
    try:
        from .agentes import auditor as _aud
        try:
            deb_aud = {**(almacen.get("ui/debates") or {}), **(nuevos_deb or {})}
        except NameError:
            deb_aud = almacen.get("ui/debates") or {}
        nuevas, _ = _aud.auditar_propuestas(nuevas, hoy, reg.propuestas, cartera or [], deb_aud,
                                            faltantes.riesgo_pais_tope(ctx),
                                            (config().get("riesgo") or {}).get("riesgo_pais_tope_bancos"),
                                            [s_.dict() for s_ in senales],
                                            float(cap.get("monto_ars") or 0) or None)
    except Exception as ex:  # el auditor nunca frena la ronda
        print(f"[auditor] propuestas: {ex}")
    try:  # 23/12: de cuánto a cuánto pasa Argentina si comprás (va al final, con la cantidad y el precio ya definitivos)
        from .agentes import exposicion as _expo
        nuevas = [_expo.anotar(ctx, e, exposicion) for e in nuevas]
    except Exception as ex:
        print(f"[exposición] {type(ex).__name__}")
    try:  # 30/12 (Clau): semáforo del momento argentino, solo en compras de acciones argentinas. Informa: no vota ni frena
        from .agentes import exposicion as _expo, semaforo_arg as _sar
        if not simular:
            nuevas = _sar.anotar_todas(nuevas, lambda tk_: _expo.clase(tk_, (ctx.titulo(tk_) or {}).get("grupo")) == "accion_ar", lambda: _sar.del_dia(almacen, hoy.isoformat()))
    except Exception as ex:
        print(f"[semáforo argentino] {type(ex).__name__}")
    try:  # 1/1/27 (Clau): acción argentina que subió mucho sin volumen: después suele quedarse atrás. Informa: no vota ni frena
        from .agentes import despegue as _des, exposicion as _expo
        if not simular:
            nuevas = _des.anotar_todas(nuevas, lambda tk_: _expo.clase(tk_, (ctx.titulo(tk_) or {}).get("grupo")) == "accion_ar", lambda: _des.del_dia(almacen, hoy.isoformat()))
    except Exception as ex:
        print(f"[despegue sin volumen] {type(ex).__name__}")
    try:  # 30/12 (Clau): T. Dabul, desempate entre los CEDEARs ya propuestos. Informa: no vota ni frena
        from .agentes import t_dabul as _td
        if not simular:
            nuevas = _td.anotar_todas(nuevas, lambda tk_: (ctx.titulo(tk_) or {}).get("grupo") == "cedears", lambda: _td.leer(hoy.isoformat()),
                                      [p_["ticker"] for p_ in reg.de_hoy(hoy) if p_.get("decision") == "pendiente"])
    except Exception as ex:
        print(f"[T. Dabul] {type(ex).__name__}")
    try:  # 31/12 (Clau): cuánto cuesta entrar y salir hoy, con las puntas que ya trajo la ronda. Informa: no vota ni frena
        from .agentes import tamano as _tam
        nuevas = [_tam.anotar_costo(ctx, e) for e in nuevas]
    except Exception as ex:
        print(f"[costo de puntas] {type(ex).__name__}")
    try:  # 29/12 (Clau): qué hecho mostraría que la idea está equivocada. Va última: solo informa, no vota ni frena
        from .agentes import equivocada as _eq
        nuevas = _eq.anotar_todas(nuevas, lambda tk_: (ctx.titulo(tk_) or {}).get("grupo"), ctx.eventos, hoy.isoformat(), None if simular else ia)
    except Exception as ex:
        print(f"[equivocada] {type(ex).__name__}")
    reg.nuevas(nuevas)

    # --- simulación en papel: 1.000 nominales de cada oportunidad/propuesta, medida en pesos ---
    try:
        sim = Simulador(almacen)
        sim.actualizar(ctx.por_simbolo, hoy)
        sim.abrir(ops, nuevas, ctx, por_ticker, hoy, ctx.hora)
        sim.guardar(cada30)
    except Exception as ex:  # nunca frena la ronda
        print(f"[simulacion] {ex}")

    # --- libreta de pronósticos: todo lo que la mesa anticipa, controlado solo (¿se dio o no?) ---
    libreta = []
    try:
        from .nucleo import pronosticos as pron
        libreta = [] if simular else (almacen.get("pronosticos/libreta") or [])
        minuto = ya.hour * 60 + ya.minute
        nuevos_p = pron.desde_anticipador(ctx.extra.get("anticipo_lista") or {}, hoy, ctx.hora)
        for ag_, l_ in (ctx.extra.get("anticipo_listas") or {}).items():
            nuevos_p += pron.desde_anticipador(l_, hoy, ctx.hora, origen=ag_)
        for ag_, l_ in (ctx.extra.get("anticipo_listas_obs") or {}).items():
            nuevos_p += [{**x, "observacion": True, "texto": "En observación (todavía no aprobó el examen): " + x["texto"]}
                         for x in pron.desde_anticipador(l_, hoy, ctx.hora, origen=ag_)]
        nuevos_p += pron.desde_anticipos(ctx.extra.get("anticipos") or [], hoy, ctx.hora)
        nuevos_p += pron.desde_ganadores([s for s in senales if s.agente in ("ganadores", "profesionales")], hoy, ctx.hora,
                                         lambda tk: (ctx.titulo(tk) or {}).get("ultimo") if minuto >= 11 * 60 else None)
        nuevos_p += pron.desde_mundo(ctx.extra.get("mundo_senales") or [], hoy, ctx.hora, lambda tk: (ctx.titulo(tk) or {}).get("ultimo") if minuto >= 11 * 60 else None)
        for e in nuevas:
            x = pron.desde_plan("jefe", e["ticker"], e["plan"], hoy, ctx.hora, e.get("resumen_jefe") or "Propuesta del Jefe", e.get("id"))
            nuevos_p += [x] if x else []
        for plazo, lista_o in (ops or {}).items():
            for o in lista_o:
                if (o.get("mesa") or {}).get("aprobada"):
                    x = pron.desde_plan("oportunidad", o["ticker"], o["plan"], hoy, ctx.hora, f"{o.get('setup', '')} ({plazo})")
                    nuevos_p += [x] if x else []
        hubo = sum(pron.anotar(libreta, p) for p in nuevos_p) > 0
        hubo = pron.actualizar(libreta, ctx.por_simbolo, hoy, minuto >= 11 * 60) or hubo
        if minuto >= 17 * 60:
            hubo = pron.cerrar_dia(libreta, hoy) or hubo
            # 19/11 (idea de Clau): operaciones en papel del Anticipador con coberturas o con movimiento esperado de 3% o más.
            # La libreta guarda las últimas 15 fechas de cada analista; esto se guarda aparte para medir 3-4 semanas antes de usarlo.
            try:
                from .agentes.ficha_frio import COBERTURAS
                papel = almacen.get("papel/anticipo") or []
                ya_p = {x.get("id") for x in papel}
                nuevos_pa = [{k: x.get(k) for k in ("id", "fecha", "hora", "ticker", "dir", "objetivo_pct", "estado", "ahora_pct", "mejor", "peor", "ref")}
                             for x in libreta if x.get("origen") == "anticipo" and x.get("dir") == 1
                             and x.get("estado") in ("se_dio", "no_se_dio", "fallo") and x.get("id") not in ya_p
                             and (str(x.get("ticker")).rstrip("D") in COBERTURAS or (x.get("objetivo_pct") or 0) >= 3)]
                if nuevos_pa:
                    almacen.put("papel/anticipo", (papel + nuevos_pa)[-2000:])
            except Exception as ex_:
                print(f"[papel anticipo] {ex_}")
        pron.podar(libreta, hoy)
        if not simular and (hubo or cada30):
            almacen.put("pronosticos/libreta", libreta)
    except Exception as ex:
        print(f"[pronosticos] {ex}")

    # --- seguimiento de propuestas y señales ---
    reg.actualizar_seguimiento({k: v for k, v in ctx.por_simbolo.items()}, hoy)
    try:  # Radar: investigación de cada alerta con lo que dijo cada analista, noticias y calendario
        radar_inv, avisos_radar = _radar_investigar(ctx, almacen, hoy, alertas_radar, por_ticker) if alertas_radar else ([], [])
    except Exception as ex:
        print(f"[radar] {ex}")
        radar_inv, avisos_radar = [], []
    try:  # seguimiento activo: mantener / subir stop / salir, con aviso si cambia
        alertas_seg = seguimiento.revisar(reg, ctx, por_ticker, lambda ss: puntaje_ticker(ss, reg, ctx))
        # 30/10: lo que tenés en tu cartera lo avisa SOLO el seguimiento de tu cartera (que revisa todo antes de decir
        # "vendé" y respeta tu stop). Antes llegaban dos avisos distintos del mismo papel (YPFD: "salir" con stop en 7.470).
        # 02/11: y lo que NO tenés (posiciones en papel del Comité, como VIST) no manda avisos: se ve en Resultados.
        alertas_seg = []
        opinion_cartera = seguimiento.opinion_cartera(ctx, cartera, por_ticker, lambda ss: puntaje_ticker(ss, reg, ctx))
    except Exception as ex:
        print(f"[seguimiento] {ex}")
        alertas_seg, opinion_cartera = [], {}
    if cada30:  # las señales se registran cada 30 minutos (para el ranking alcanza y cuida las escrituras)
      reg.guardar_senales(hoy, [s.dict() for s in senales],
                        {k: v["ultimo"] for k, v in ctx.por_simbolo.items() if v.get("ultimo")})
    reg.guardar(cada30 or bool(nuevas))
    cache.guardar()

    # --- informe de cada analista (IA solo cada ~30 min para cuidar el costo) ---
    minuto = ya.hour * 60 + ya.minute
    informes = informes_mod.todos(ctx, ia if (forzar or minuto % 30 < 5) else None)
    previos = (estado_ui.get("informes") or {})
    for k, v in informes.items():
        pv = previos.get(k) or {}
        if "lectura_ia" in v:
            v["lectura_ia_hora"] = ctx.hora
        elif pv.get("lectura_ia") or pv.get("lectura_ia_previa"):
            v["lectura_ia_previa"] = pv.get("lectura_ia") or pv.get("lectura_ia_previa")
            v["lectura_ia_hora"] = pv.get("lectura_ia_hora")

    # --- estado para la web ---
    # --- tus cobros: cuánto cobrás, de qué y cuándo (renta y amortización de tu cartera) ---
    mis_cobros, flujos_cartera, avisos_cobro = [], {}, []
    try:
        from .datos import cobros as cob
        tks_cart = [c.get("ticker", "").upper() for c in cartera if c.get("ticker")]
        propios = {**{k: v for k, v in eventos_mod.flujos_bonos(almacen).items() if k in tks_cart},
                   **{k: {**v, "fuente": "cargado"} for k, v in (ctx.extra.get("ons_usuario") or {}).items() if k in tks_cart}}
        mae_f = {} if simular else cob.asegurar_flujos(almacen, tks_cart, hoy, ya_tienen=set(propios))
        flujos_cartera = {**mae_f, **propios}
        mis_cobros = cob.proximos(cartera, flujos_cartera, hoy, 60) + cob.vencimientos_lecap(cartera, ctx, hoy, 60)
        mis_cobros.sort(key=lambda c: (c["fecha"], c["ticker"]))
        avisados = almacen.get("cobros/avisados") or {}
        if not simular and avisados.get("fecha") != hoy.isoformat():
            avisos_cobro = [{"fecha": hoy.isoformat(), "hora": ctx.hora, "ticker": "COBROS-" + a["cuando"], "texto": a["texto"]}
                            for a in cob.avisos(mis_cobros, hoy)]
            almacen.put("cobros/avisados", {"fecha": hoy.isoformat(), "n": len(avisos_cobro)})
    except Exception as ex:
        print(f"[cobros] {ex}")

    proy_cartera = {}
    try:  # proyección de cada cosa que tenés: consejo (mantener, sumar, vender), objetivo, piso y rango a 1 mes
        from .agentes import proyeccion
        # precio en EE.UU. del cierre anterior (para pasar el objetivo de los analistas a pesos)
        precio_usa = {} if simular else ((almacen.get("profesionales/lista") or {}).get("precios_usd") or {})
        cons_d = {} if simular else ((almacen.get("profesionales/consensos") or {}).get("datos") or {})
        panel_prev = {} if simular else ((almacen.get("ui/panel") or {}).get("titulos") or {})
        def _tit(tk):  # si en esta ronda no vino el papel, el último precio conocido
            t = ctx.titulo(tk)
            if t and t.get("ultimo"):
                return t
            x = panel_prev.get(tk)
            return {"ultimo": x[0], "grupo": x[4]} if x and x[0] else None
        proy_cartera = proyeccion.para_cartera(cartera, _tit, cache.velas, opinion_cartera, reg.propuestas, cons_d, precio_usa,
                                               (ctx.extra.get("ministro") or {}).get("cartera"), mis_cobros, (prot or {}).get("penitencia"),
                                               {str(x.get("ticker", "")).upper(): (x.get("alertas") or []) + next((c.get("alertas") or [] for c in cartera
                                                if str(c.get("ticker", "")).upper() == str(x.get("ticker", "")).upper()), [])
                                                for x in list(ctx.lista or []) + list(cartera)}, ctx.hora,
                                               [] if simular else (almacen.get("pronosticos/libreta") or [])[:RECIENTES])
    except Exception as ex:
        print(f"[proyeccion] {ex}")

    # 22/12: lo tuyo que en esta ronda vino sin precio (antes figuraba como "Renta fija: mantener" y el parte decía "sin alarmas")
    faltan_precio = []
    try:
        faltan_precio = faltantes.sin_precio(cartera, ctx.titulo, {} if simular else (almacen.get("ui/panel") or {}).get("titulos") or {},
                                             set(flujos_cartera) | set(ctx.extra.get("ons_usuario") or {}) | set(eventos_mod.flujos_bonos(almacen)))
        for tk_ in faltan_precio:
            if not (proy_cartera.get(tk_) or {}).get("precio"):
                proy_cartera[tk_] = faltantes.ficha_sin_precio(tk_)
    except Exception as ex:
        print(f"[faltantes] {ex}")
    fallo_veredicto = False

    seg_cartera, avisos_cartera = {}, []
    from .agentes import seguimiento_compras as _sc
    try:  # 03/12: compras grandes que la mesa sigue sola (sección de Resultados)
        seg_compras = _sc.cargar(almacen) if not simular else []
    except Exception as ex:
        print(f"[compras grandes] {ex}")
        seg_compras = []
    try:  # seguimiento diario de cada cosa que tenés: plazo, qué cambió hoy y opciones (la decisión es tuya)
        from .agentes import seguimiento_cartera as segc, salida as _salida
        foto = {} if simular else (almacen.get("cartera/foto") or {})
        ayer_f = foto if (foto.get("fecha") or "") < hoy.isoformat() else (foto.get("previa") or {})
        avis = {} if simular else (almacen.get("cartera/avisados") or {})
        antes_av = dict(avis)
        seg_cartera, avisos_cartera = segc.armar(cartera, proy_cartera, opinion_cartera, reg.propuestas,
                                                 [] if simular else (almacen.get("pronosticos/libreta") or [])[:RECIENTES],
                                                 ayer_f.get("tks") or {}, avis, hoy, ctx.hora, ctx.eventos,
                                                 {tk: [{"dir": s_.direccion, "fuerza": s_.fuerza, "texto": s_.texto, "agente": s_.agente} for s_ in ss if s_.agente in ("mundo", "hechos_emisor", "noticias")]
                                                  for tk, ss in por_ticker.items()},
                                                 {x_["ticker"] for l_ in [ctx.extra.get("anticipo_lista") or {}] + list((ctx.extra.get("anticipo_listas") or {}).values())
                                                  for x_ in (l_.get("lista") or [])},
                                                 # 12/11: al llegar a tu precio con ganancia, los agentes analizan si vender o dejar correr
                                                 lambda tk_, pr_, co_, ou_, op_: _salida.analizar(
                                                     tk_, pr_, co_, ou_, [v_ for v_ in (ctx.cache.velas(tk_) if ctx.cache else []) if v_.get("fecha") != hoy.isoformat()],
                                                     ctx.titulo(tk_), (ctx.titulo(tk_) or {}).get("grupo"), op_.get("a_favor"), op_.get("en_contra"), ctx.hora))
        # 02/11: si hoy decidiste MANTENER un papel, la mesa no te vuelve a pedir que lo vendas por la misma razón el
        # mismo día. Solo vuelve a avisar si toca su alarma de venta (eso es una razón nueva).
        dec_ = {} if simular else (almacen.get("usuario/decisiones_cartera") or {})
        dec_ = dec_ if isinstance(dec_, dict) else {}
        for tk_, g_ in seg_cartera.items():
            d_ = dec_.get(tk_) or {}
            if d_.get("fecha") == hoy.isoformat() and d_.get("accion") == "mantener" and g_.get("sugerida") in ("vender_mitad", "vender_todo") \
                    and not (g_.get("piso") and g_.get("precio") and g_["precio"] <= g_["piso"]):
                g_["aviso_mesa"] = g_.get("por_que")
                g_["sugerida"] = "mantener"
                g_["titular"], g_["color"] = f"MANTENER (tu decisión de hoy) · alarma en {g_['piso']:,.0f}".replace(",", "."), "verde"
                g_["por_que"] = "Decidiste mantener hoy. La mesa lo respeta y te avisa solo si toca la alarma de venta. Lo que veía la mesa: " + (g_["aviso_mesa"] or "")
                for o_ in g_.get("opciones") or []:
                    o_["sugerida"] = o_["accion"] == "mantener"
                avisos_cartera = [x_ for x_ in avisos_cartera if not str(x_.get("ticker", "")).startswith(tk_)]
        compras_rev = []
        try:  # 06/11: analista de volúmenes de tu cartera (compra o venta fuera de lo normal, con lo que dice la historia)
            from .agentes import volumen_cartera as _vc
            avisos_cartera += _vc.avisos(cartera, ctx.titulo, (lambda tk_: ctx.cache.velas(tk_) if ctx.cache else []), hoy.isoformat(), ctx.hora, avis)
            # y compras grandes en cualquier acción argentina (06/11: "si no me avisás me lo pierdo")
            # 20/11 (Clau: "no me avises; que revise automáticamente el Comité antes y después si entro o no me avisás"):
            # la compra grande ya no llega cruda: la mesa la revisa (ficha en frío, noticias, punta) y avisa ENTRAR o NO ENTRAR
            from .agentes import revision_compra as _rc
            for cg_ in _vc.compras_mercado(ctx.grupo("acciones"), (lambda tk_: ctx.cache.velas(tk_) if ctx.cache else []), hoy.isoformat(), ctx.hora, avis,
                                           {str(c_.get("ticker") or "").upper() for c_ in cartera}):
                try:
                    compras_rev.append(_rc.revisar(ctx, almacen, cg_, noticias_de=lambda tks: _noticias_papeles(ctx, almacen, hoy, tks, simular)))
                except Exception as ex_rc:
                    print(f"[revision compra] {ex_rc}")
            # 03/12 (Clau, CADO): cada compra grande revisada se sigue sola un mes para aprender si la mesa acertó;
            # el aviso dice cómo le fue antes a la mesa con el mismo veredicto
            for r_ in compras_rev:
                r_["texto"] = (r_.get("texto") or "") + _sc.frase_aviso(seg_compras, bool(r_.get("entrar")))
            if not simular and (_sc.anotar(seg_compras, compras_rev, hoy, ctx.hora) or almacen.get("papel/compras_grandes") is None):
                almacen.put("papel/compras_grandes", seg_compras)
        except Exception as ex_v:
            print(f"[volumen cartera] {ex_v}")
        fb_ = [] if simular else (almacen.get("usuario/feedback_avisos") or [])
        avisos_cartera, fuera_ = segc.auditar(avisos_cartera, ctx.titulo, hoy, ctx.hora, dec_, fb_ if isinstance(fb_, list) else [])
        if fuera_:
            print("[auditor] avisos descartados: " + "; ".join(fuera_))
            if not simular:
                log_ = almacen.get("auditor/descartes") or []
                almacen.put("auditor/descartes", ([{"fecha": hoy.isoformat(), "hora": ctx.hora, "motivo": m_} for m_ in fuera_] + log_)[:200])
        if avis != antes_av and not simular:
            almacen.put("cartera/avisados", avis)
    except Exception as ex:
        print(f"[seguimiento_cartera] {ex}")

    mesa_opciones = _mesa_opciones(ctx, almacen, iol, hoy, cartera, opinion_cartera, por_ticker, reg, cada30, simular)
    eventos_cal = _calendario(almacen, ctx, hoy, ops, abiertas, cartera, simular)  # antes del resumen: carga licitaciones y avisos

    resumen = {
        "fecha": hoy.isoformat(), "hora": ctx.hora, "clima": ctx.extra.get("clima_estado"),
        "indicadores": {k: ctx.extra.get(k) for k in ("mep_al30", "ccl_al30", "canje_pct", "spread_gd_al_30",
                                                       "brecha_mep_pct", "caucion_tna", "ccl_cedears_mediana")},
        "riesgo_pais": ctx.riesgo_pais, "riesgo_pais_ayer": ctx.riesgo_pais_ayer, "dolares": ctx.dolares,
        "reservas": ctx.reservas,
        "senales": [s.dict() for s in _senales_ui(senales)],
        "hablaron": dict(Counter(s.agente for s in senales)),
        "evaluados": [{k: e[k] for k in ("ticker", "puntaje", "plan", "riesgo")} for e in evaluados],
        "nuevas": [n["id"] for n in nuevas],
        "lista": {tk: ctx.por_simbolo.get(tk) for tk in ctx.tickers_lista()},
        "precios": {tk: {**{k: ctx.por_simbolo[tk].get(k) for k in ("ultimo", "variacion", "compra", "venta", "grupo")}, **origen_precio(ctx.por_simbolo[tk])}
                    for tk in set(ctx.tickers_lista()) | set(abiertas) | set(ctx.extra["ons_usuario"])
                    | {c.get("ticker", "").upper() for c in cartera} if tk in ctx.por_simbolo},
        "tir_ons": ctx.extra.get("tir_ons"),
        "consumo_iol": consumo.resumen(), "ia_llamadas": ia.llamadas,
        "esperanza": reg.esperanza_mesa(),
        "informes": informes,
        "oportunidades": {k: [o for o in v if o["mesa"]["aprobada"]] for k, v in ops.items()},
        "oportunidades_observadas": sum(1 for v in ops.values() for o in v if not o["mesa"]["aprobada"]),
        "aprendizajes": _aprendizajes(),
        "compras_grandes": _compras_grandes(ctx, seg_compras),
        "opinion_cartera": opinion_cartera,
        "economista": ctx.extra.get("regimen"),
        "wallstreet": ctx.extra.get("wallstreet"),
        "cripto": {k: v for k, v in (ctx.extra.get("cripto") or {}).items() if k != "ens"},
        "adr": ctx.extra.get("adr_tabla"),
        "radar": radar_inv,
        "anticipos": ctx.extra.get("anticipos"),
        "licitaciones_noticias": ctx.extra.get("licitaciones_noticias"),
        "licitaciones_avisos": ctx.extra.get("licitaciones_avisos"),
        "mae": ctx.extra.get("mae"),
        "mundo": ctx.extra.get("mundo"),
        "ministro": ctx.extra.get("ministro"),
        "ganadores": ctx.extra.get("ganadores"),
        "profesionales": ctx.extra.get("profesionales"),
        "protecciones": prot,
        "comite": comite_estado,
        "proyeccion_cartera": proy_cartera,
        "opciones": mesa_opciones,
        "ws_vivo": _ws_vivo(ctx, almacen, cartera, ya, hoy, simular),
        "dolar_mep": _dolar_mep(ctx, simular),
        "ratios": ctx.extra.get("ratios"),
        "asimetria": _asimetria(ctx, cartera, hoy, None if simular else almacen),
        "curvas": None if simular else almacen.get("macro/curvas"),
        "graficos": _graficos(ctx, cartera, seg_cartera, proy_cartera, None if simular else almacen),
        "seguimiento_cartera": seg_cartera,
        "memoria": None if simular else (almacen.get("memoria/papeles") or {}),
        "pronosticos": libreta[:200],
        "reunion": None if simular else almacen.get("revision/ultima"),
        "alertas_disparadas": None if simular else (almacen.get("alertas/disparadas") or {}),
        "mae_dias": None if simular else [{"fecha": d["fecha"], "resumen": d["resumen"]}
                                          for d in ((almacen.get("mae/comparacion") or {}).get("dias") or [])[-20:]],
        "anticipo_lista": ctx.extra.get("anticipo_lista"),
        "anticipo_listas": ctx.extra.get("anticipo_listas"),
        "anticipo_estadistica": None if simular else almacen.get("anticipo/estadistica"),
        "eventos": eventos_cal,
        "flujos_bonos": flujos_cartera or {k: v for k, v in eventos_mod.flujos_bonos().items()
                                           if k in {c.get("ticker", "").upper() for c in cartera}},
        "cobros": mis_cobros,
        "renta_fija": None if simular else almacen.get("renta_fija/propuestas"),
        "reglas": yaml.safe_load((RAIZ / "config" / "reglas.yaml").read_text(encoding="utf-8")) if (RAIZ / "config" / "reglas.yaml").exists() else [],
    }
    # (17/11: ui/estado se guarda más abajo, después de los avisos, para llevar el parte de la ronda sin otra escritura)
    # foto compacta de TODOS los paneles para el Asistente (sin gastar consultas extra)
    if cada30 or ya.minute % 15 < 5:
      almacen.put("ui/panel", {"fecha": hoy.isoformat(), "hora": ctx.hora, "titulos": {
        tk: [round(t.get("ultimo") or 0, 4), round(t["variacion"], 2) if t.get("variacion") is not None else None,
             t.get("compra"), t.get("venta"), t.get("grupo")]
        for tk, t in ctx.por_simbolo.items() if t.get("ultimo")}})
    previas = almacen.get("ui/alertas") or []
    ya_avisadas = {(a["fecha"], a["ticker"]) for a in previas}
    try:
        # 03/12: si suena una alarma de venta de tu cartera, todos los agentes analizan el papel y el supervisor da o no el ok
        from .agentes import veredicto_alarma as _va
        est_va = {"senales": [s_.dict() for s_ in senales], "seguimiento_cartera": seg_cartera, "opinion_cartera": opinion_cartera,
                  "proyeccion_cartera": proy_cartera, "reglas_historia": almacen.get("historia/reglas_salida"),
                  "juicios_eval": almacen.get("historia/juicios_eval"), "precios": {tk_: {"ultimo": t_.get("ultimo"), "grupo": t_.get("grupo")}
                                                                   for c_ in cartera if (t_ := ctx.titulo(str(c_.get("ticker", "")).upper()))
                                                                   for tk_ in [str(c_.get("ticker", "")).upper()]}}

        def _analisis(it_, p_, nivel_):
            tk_ = str(it_.get("ticker", "")).upper()
            ex_ = {} if simular else _va.extras_de(almacen, tk_, hoy)
            deb_ = _va.armar_debate(tk_, it_, est_va, ex_, None if simular else ia)
            return _va.analizar(tk_, it_, p_, nivel_, est_va, ex_, deb_)
        # 03/12 (Clau: "no me interesan mis alarmas, me interesa el análisis diario de todos los analistas más las noticias"):
        # acá solo avisan las de Mi lista (para entrar). 27/12: las de tu cartera volvieron a avisar, desde _avisos_alarma.
        alertas_niv = _alertas_niveles(ctx, lista, almacen, simular,
                                       de_lista={id(x) for x in lista if isinstance(x, dict)} - {id(c) for c in cartera},
                                       analisis=_analisis)
    except Exception as ex:
        print(f"[alertas de nivel] {ex}")
        alertas_niv = []
    try:
        avisos_cartera, avisos_ver = _veredictos_cartera(ctx, almacen, cartera, hoy, seg_cartera, avisos_cartera, est_va, ia, simular,
                                                          faltan_precio)
        alertas_niv += avisos_ver
    except Exception as ex:
        print(f"[veredicto del día] {ex}")
        fallo_veredicto = True
    # 02/11: a vos solo te llega lo que es tuyo (cartera y Mi lista), tus cobros y las compras que aprueba el Comité.
    # El radar del resto del mercado lo usan los agentes por dentro y se ve en Hoy › Más del mercado, sin aviso.
    tuyos_ = {str(c.get("ticker", "")).upper() for c in cartera} | {str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() for x in lista or []}
    base_ = lambda t: t.split(" ")[0].replace("📡", "").strip().upper()
    avisos_radar = [a_ for a_ in avisos_radar if base_(a_["ticker"]) in tuyos_ or base_(a_["ticker"])[:-1] in tuyos_]
    alertas_lista = [a for a in alertas_seg + avisos_radar + _alertas_lista(ctx, lista) if (a["fecha"], a["ticker"]) not in ya_avisadas]
    alertas_lista += alertas_niv  # las de nivel avisan siempre (cada una una sola vez)
    alertas_lista += avisos_cobro  # cobros de hoy / mañana / la semana (una vez por día)
    alertas_lista += avisos_cartera  # la sugerencia sobre algo que tenés cambió: decidir en la app
    try:
        alertas_lista += sorted(compras_rev, key=lambda x: not x.get("entrar"))  # 20/11: compras grandes ya revisadas
    except NameError:
        pass
    # 22/11: el Vigía avisa si un agente que casi siempre habla lleva varias rondas mudo (una fuente que se cayó en silencio)
    vigia_estado = estado_ui.get("vigia")
    if not simular and "11:30" <= (ctx.hora or "") <= "16:55":  # con el mercado andando (antes de las 11 varios callan siempre)
        try:
            from .nucleo import vigia as _vig
            vigia_estado, avisos_vig = _vig.actualizar(estado_ui.get("vigia"), {s_.agente for s_ in senales}, hoy.isoformat(), ctx.hora or "",
                                                       libres=ctx.extra.get("vigia_libres") or set())
            alertas_lista += avisos_vig
        except Exception as ex:
            print(f"[vigia] {ex}")
    # 17/11: "buen día": la primera ronda con el mercado abierto avisa que la mesa arrancó, con lo principal del día
    bd_ahora = False
    try:
        if not simular and "11:00" <= (ctx.hora or "") <= "12:30" and (almacen.get("avisos/buen_dia") or "") != hoy.isoformat():
            alertas_lista.append(_buen_dia(ctx, cartera, eventos_cal, hoy))
            almacen.put("avisos/buen_dia", hoy.isoformat())
            bd_ahora = True
    except Exception as ex:
        print(f"[buen dia] {ex}")
    # 20/11 (criterio de Clau): primero TU CARTERA (noticias, alarmas, libros, tiempo estimado), después las oportunidades
    try:
        if (not simular and not bd_ahora and "11:05" <= (ctx.hora or "") <= "13:00"
                and (almacen.get("avisos/cartera_hoy") or "") != hoy.isoformat()):
            from .agentes import cartera_hoy as _ch
            ch = _ch.armar(ctx, almacen, cartera or [], hoy, noticias_de=lambda tks: _noticias_papeles(ctx, almacen, hoy, tks, simular))
            if ch:
                alertas_lista.append(ch)
                almacen.put("cartera/hoy", ch)
            almacen.put("avisos/cartera_hoy", hoy.isoformat())
    except Exception as ex:
        print(f"[cartera hoy] {ex}")
    # 17/11: parte de cada ronda ("Ronda 14:05: sin cambios" o "Atención: ..."). Va dentro de ui/estado, que ya se
    # guarda en cada ronda: no suma escrituras de KV. El Worker lo usa para el aviso al celular cuando no hay otro.
    try:
        sin_rev = faltan_precio or fallo_veredicto or faltantes.sin_seguimiento(cartera, ctx.titulo, seg_cartera)
        parte = _parte_ronda(ctx, hoy, nuevas, avisos_cartera, alertas_lista, evaluados, debatidos, elegidos, cupo, cartera, bool(sin_rev))
        prev_p = estado_ui.get("partes") if (estado_ui.get("partes") or [{}])[0].get("fecha") == hoy.isoformat() else []
        # si falló el veredicto, nada de lo tuyo con precio se terminó de revisar
        parte = faltantes.marcar_parte(parte, list(dict.fromkeys(
            faltan_precio + faltantes.sin_seguimiento(cartera, ctx.titulo, {} if fallo_veredicto else seg_cartera))), prev_p)
        parte = faltantes.avisar_respaldo(parte, cartera, ctx.titulo)
        modo = (almacen.get("usuario/aviso_ronda") or {}).get("modo") or "cada_ronda"
        ult_push = next((x["hora"] for x in prev_p if x.get("push")), "")
        parte["push"] = bool(not simular and (parte["nivel"] != "sin_cambios" or modo == "cada_ronda"
                                              or (modo == "cada_hora" and ult_push[:2] != (ctx.hora or "")[:2])))
        estado_ui_partes = ([parte] + list(prev_p or []))[:90]
    except Exception as ex:
        print(f"[parte] {ex}")
        parte, estado_ui_partes = None, estado_ui.get("partes") or []
    auditor_estado = None
    try:  # 11/12: lo que encontró el auditor en esta ronda queda guardado (La oficina y el informe del viernes)
        from .agentes import auditor as _aud
        if simular:
            _aud._PENDIENTES.clear()
        else:
            _aud.volcar(almacen, ctx.hora or "")
            auditor_estado = _aud.resumen_ui(almacen, hoy)
    except Exception as ex:
        print(f"[auditor] {ex}")
    colas_estado = None
    try:  # 15/12 (Clau: "agregalo en la oficina"): el Analista de Colas mira tu cartera y Mi lista en cada ronda
        from .agentes import colas as _colas
        termo_ = (mesa_opciones or {}).get("termometro") or {}
        colas_estado = _colas.para_oficina(ctx, cartera or [], lista or [], ivs=termo_.get("ivs") if termo_.get("fecha") == hoy.isoformat() else None)
    except Exception as ex:
        print(f"[colas] oficina: {ex}")
    entrenador_estado = estado_ui.get("entrenador")  # si falla, queda lo de la ronda anterior (con la foto de tus alarmas)
    try:  # 23/12: el Entrenador mira cómo se opera (ventas, alarmas, hábitos). Informa: no vota ni frena
        if not simular:
            from .agentes import entrenador as _ent
            entrenador_estado = _ent.armar(almacen.get("usuario/operaciones") or [], almacen.get("usuario/cartera") or [], cache.velas,
                                           lambda tk_: (ctx.titulo(tk_) or {}).get("ultimo"), hoy.isoformat(), entrenador_estado, seg_cartera, exposicion)
    except Exception as ex:
        print(f"[entrenador] {ex}")
    almacen.put("ui/estado", {**estado_ui, **resumen, "dia": dia, "parte": parte, "partes": estado_ui_partes, "vigia": vigia_estado,
                              "auditor": auditor_estado, "colas": colas_estado, "entrenador": entrenador_estado})
    if alertas_lista:
        almacen.put("ui/alertas", (alertas_lista + previas)[:60])
    consumo.guardar()

    if (nuevas or alertas_lista or (parte or {}).get("push")) and not simular:
        # 19/11: push.avisar maneja las suscripciones vencidas y, si un aviso importante no llega, usa el respaldo
        # 16/12: el texto va dentro del push y se arma igual que en el Worker (textoAviso): antes el celular lo pedía
        # al Worker y KV podía devolver la ronda anterior (CLS 15:50 se mostró como "sin cambios", sin sonar).
        av = contenido_aviso(nuevas, parte, alertas_lista + previas, hoy.isoformat(), ctx.hora or "")
        av = con_sonido_cada_hora(av, almacen.get("push/ultimo_sonoro"), time.time())
        push.avisar(almacen, av["titulo"], av["cuerpo"], av["importante"], av.get("silencioso", False), av.get("tag"))
    return {"corrio": True, "nuevas": len(nuevas), "senales": len(senales), "consumo": consumo.resumen(),
            "diagnostico": {"anticipo": ctx.extra.get("anticipo_diag"), "kv_escrituras": getattr(almacen, "escrituras", None), "kv_omitidas": getattr(almacen, "omitidas", None),
                            "kv_claves": [k.split("/")[0] + "/" + k.split("/")[1][:12] for k in getattr(almacen, "escritas", [])],
                            "paneles": {g: len(t) for g, t in paneles.items()},
                            "riesgo_pais": ctx.riesgo_pais.get("valor"), "rp_ayer": ctx.riesgo_pais_ayer,
                            "dolares": sorted(k for k in ctx.dolares if not k.startswith("_")),
                            "noticias": len(ctx.noticias), "con_historial": len(cache.indice),
                            "ia": ia.disponible, "agentes": sorted({s.agente for s in senales}),
                            "ejemplo_soberanos": [t["simbolo"] for t in paneles.get("soberanos", [])[:8]],
                            "ejemplo_cedears": [t["simbolo"] for t in paneles.get("cedears", [])[:8]]}}


_IMP = re.compile(r"salir|stop|balance|cancel|vend|🚨", re.I)


SONORO_CADA = 60 * 60  # 21/12 (Clau: "no veo mensajes"): un parte con sonido por hora aunque no haya novedades


def con_sonido_cada_hora(av: dict, ultimo_sonoro, ahora_ts: float) -> dict:
    """Si el aviso es un parte silencioso y no sonó nada en la última hora, sale con sonido para que se vea
    que la mesa sigue andando."""
    if not av.get("silencioso"):
        return av
    try:
        ult = float(ultimo_sonoro or 0)
    except (TypeError, ValueError):
        ult = 0.0
    if ahora_ts - ult < SONORO_CADA:
        return av
    if str(av.get("titulo") or "").startswith("⚠️"):  # 22/12: si algo no se pudo revisar, no va con "✅ La mesa sigue andando"
        return {**av, "silencioso": False, "tag": "mesa"}
    return {**av, "silencioso": False, "tag": "mesa", "titulo": f"✅ La mesa sigue andando · {av.get('titulo') or 'sin cambios'}"}


def contenido_aviso(nuevas: list, parte: dict | None, alertas: list, fecha: str, hora: str) -> dict:
    """Texto de la notificación de esta ronda. Mismo orden y textos que textoAviso del Worker (worker/src/index.js)."""
    def n(x):  # como toLocaleString("es-AR", {maximumFractionDigits: 2})
        if not isinstance(x, (int, float)):
            return str(x)
        t = f"{x:,.2f}".rstrip("0").rstrip(".")
        return t.replace(",", "X").replace(".", ",").replace("X", ".")
    ult = alertas[0] if alertas else None
    if ult and ult.get("tipo") in ("informe", "revision") and ult.get("fecha") == fecha:
        return {"importante": False, "titulo": ult.get("ticker"), "cuerpo": ult.get("texto")}
    a = next((x for x in alertas if x.get("fecha") == fecha and x.get("hora") == hora), None)
    if nuevas:
        p = nuevas[0]; pl = p.get("plan") or {}
        if p.get("linea") == "posicion":
            cant = f"{p['cantidad_sugerida']} unidades (~${n(p.get('monto_sugerido'))}) · " if p.get("cantidad_sugerida") else ""
            return {"importante": True, "titulo": f"📅 Posición de {p.get('meses')} meses: comprar {p['ticker']} a {n(pl.get('entrada'))}",
                    "cuerpo": f"{cant}alarma {n(pl.get('stop'))}. Entrá para ver por qué y decidir."}
        px = p.get("precio_al_proponer")
        if px and pl.get("entrada") and px > pl["entrada"] * 1.005:
            tit = f"🗳️ Comité: comprar {p['ticker']} solo si baja a {n(pl['entrada'])} (hoy {n(px)})"
        else:
            tit = f"🗳️ Comité: comprar {p['ticker']} con límite {n(pl.get('entrada'))}"
        mas = f"(+{len(nuevas) - 1} más) " if len(nuevas) > 1 else ""
        plazo = f" · plazo {p['ruedas']} ruedas" if p.get("ruedas") else ""
        return {"importante": True, "titulo": tit,
                "cuerpo": f"Objetivo {n(pl.get('objetivo'))} · stop {n(pl.get('stop'))}{plazo}. {mas}Entrá para ver los votos y decidir."}
    if a and a.get("tipo") == "cartera_hoy":
        at = a.get("atencion") or 0
        return {"importante": at > 0, "titulo": f"📋 Tu cartera hoy{f': {at} para mirar' if at else ': nada urgente'}", "cuerpo": a.get("texto")}
    if parte and parte.get("push") and not (a and a.get("tipo") == "buen_dia"):
        sin = parte.get("nivel") == "sin_cambios"
        imp = not sin and bool(re.search(r"salir|stop|balance|cancel|vend|🚨|compra", f"{parte.get('texto')}{parte.get('titulo')}", re.I))
        return {"importante": imp, "titulo": parte.get("titulo"), "cuerpo": parte.get("texto"), "silencioso": sin,
                "tag": "mesa-ronda" if sin else "mesa"}
    if a:
        imp = a.get("tipo") != "buen_dia" and bool(_IMP.search(a.get("texto") or ""))
        return {"importante": imp, "titulo": f"{'⚠️ ' if imp else ''}{a.get('ticker')}", "cuerpo": a.get("texto")}
    return {"importante": False, "titulo": "Mesa de dinero", "cuerpo": "Hay novedades en la mesa."}


def _ar(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# 03/11: los papeles con opciones habilitadas en Cocos (lo que se puede operar de verdad)
def _dolar_mep(ctx, simular) -> dict | None:
    """18/12: ranking del dólar MEP por papel (bono/ON/CEDEAR en pesos → misma línea en dólares), de más barato a más caro."""
    try:
        from .agentes import dolar_mep
        ced912 = [] if simular else gratis.data912("cedears")  # las líneas D de CEDEARs que el panel de IOL no trae
        r = dolar_mep.calcular([("bono", ctx.grupo("soberanos")), ("bono", ctx.grupo("bonos")), ("on", ctx.grupo("ons")),
                                ("cedear", ctx.grupo("cedears")), ("cedear", ced912)], ctx.extra.get("mep_al30"))
        try:  # 21/12: si el MEP de hoy está caro o barato contra su historia (ratio AL30/AL30D con bandas)
            from .agentes import ratios as _ratios
            r["historia"] = _ratios.mep_historia(ctx.extra.get("ratios"))
        except Exception as e:
            print(f"[dolar_mep] historia: {e}")
        return r
    except Exception as e:
        print(f"[dolar_mep] {e}")
        return None


def _ws_vivo(ctx, almacen, cartera, ya, hoy, simular) -> dict | None:
    """05/11: lectura de la rueda de Nueva York mientras está abierta (Yahoo, gratis; no gasta cupo de IOL)."""
    if simular:
        return None
    try:
        from .agentes import ws_vivo, adr as _adr
        from .datos import gratis as _g
        propios = {}
        for c in cartera or []:
            tk = str(c.get("ticker") or "").upper()
            t = ctx.titulo(tk) or {}
            if t.get("grupo") == "cedears":
                propios[tk[:-1] if tk[-1:] in ("D", "C") and ctx.titulo(tk[:-1]) else tk] = tk
            elif tk in _adr.ADRS:
                propios[_adr.ADRS[tk]] = f"{tk} (ADR {_adr.ADRS[tk]})"
        h = almacen.get("wsvivo/hist") or {}
        if h.get("fecha") != hoy.isoformat():  # 10 años de QQQ, una vez por día
            q = _g.yahoo("QQQ", "10y")
            if q:
                h = {"fecha": hoy.isoformat(), "qqq": q}
                almacen.put("wsvivo/hist", h)
        tit = [n["titulo"] for n in _g.buscar_noticias("Wall Street Nasdaq", horas=6, max_items=3)]
        return ws_vivo.lectura(ya, propios, h, tit)
    except Exception as ex:
        print(f"[ws vivo] {ex}")
        return None


def _compras_grandes(ctx, lista: list) -> list[dict]:
    """03/12: sección "Compras grandes" de Resultados: cada caso seguido, con su precio de referencia y cómo va."""
    out = []
    for x in sorted(lista or [], key=lambda y: y.get("fecha", ""), reverse=True)[:40]:
        t = ctx.titulo(x.get("ticker")) or {}
        ahora = t.get("ultimo") or (list((x.get("cierres") or {}).values()) or [None])[-1]
        ref = x.get("precio_ref")
        out.append({"ticker": x.get("ticker"), "fecha": x.get("fecha"), "hora": x.get("hora"), "entrar": x.get("entrar"),
                    "motivos": x.get("motivos") or [], "precio_ref": ref, "ahora": ahora,
                    "dif_pct": round((ahora / ref - 1) * 100, 2) if ahora and ref else None,
                    "ruedas": len(x.get("cierres") or {}), "resultados": x.get("resultados") or {}})
    return out


def _parte_ronda(ctx, hoy, nuevas, avisos_cartera, alertas, evaluados, debatidos, elegidos, cupo, cartera, sin_revisar: bool = False) -> dict:
    """17/11: una línea por ronda: qué se decidió (incluido "no invertir") y por qué, en criollo."""
    hora = ctx.hora or ""
    corto = lambda t, n=150: (t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…")
    linea = lambda a: f"{a.get('ticker', '')}: {a.get('texto', '')}".strip(": ")

    def completo(d: dict, todo: str) -> dict:
        # 18/12 (Clau: "hay avisos como el de 12.20 que no veo completos"): el parte va corto (notificación),
        # pero en Hoy se puede abrir el texto entero y todos los avisos de la ronda, no solo el primero
        todo = (todo or "").strip()
        if todo and todo != d.get("texto"):
            d["detalle"] = todo[:4000]
        return d
    n_mira = len(ctx.por_simbolo or {})
    if nuevas:
        tks = ", ".join(n["ticker"] for n in nuevas[:3])
        return {"fecha": hoy.isoformat(), "hora": hora, "nivel": "atencion",
                "titulo": f"🟢 Ronda {hora}: atención, propuesta de compra",
                "texto": f"El Comité propone comprar {tks}. Entrá a ver el plan y decidir vos (la mesa no opera sola)."
                         + (f" Además, en tu cartera: {corto(linea(avisos_cartera[0]))}" if avisos_cartera else "")}  # 27/12: que no quede tapado
    rev = [a for a in alertas if a.get("tipo") == "compra_grande_rev"]
    if any(a.get("entrar") for a in rev):
        a = next(a for a in rev if a.get("entrar"))
        return completo({"fecha": hoy.isoformat(), "hora": hora, "nivel": "atencion",
                "titulo": f"⭐ Ronda {hora}: la mesa dice ENTRAR en {a['ticker'].split(':')[0].replace('⭐', '').strip()}",
                "texto": corto(a.get("texto", ""), 300)}, a.get("texto", ""))
    if avisos_cartera:
        a = avisos_cartera[0]
        return completo({"fecha": hoy.isoformat(), "hora": hora, "nivel": "atencion",
                "titulo": f"🟠 Ronda {hora}: atención con tu cartera",
                "texto": corto(linea(a)) + (f" (+{len(avisos_cartera) - 1} más)" if len(avisos_cartera) > 1 else "")},
                        "\n\n".join(linea(x) for x in avisos_cartera))
    if rev:
        a = rev[0]
        return completo({"fecha": hoy.isoformat(), "hora": hora, "nivel": "novedad", "importante": False,
                "titulo": f"🔍 Ronda {hora}: {a['ticker']}",
                "texto": corto(a.get("texto", ""), 260)}, a.get("texto", ""))
    otras = [a for a in alertas if a.get("tipo") != "buen_dia"]
    if otras:
        a = otras[0]
        # 24/11 (Clau: "no tengo más IBB"): lo que está solo en Mi lista no es "lo tuyo"; se dice dónde está
        en_cart = {str(c.get("ticker", "")).upper() for c in cartera or []}
        tk_a = str(a.get("ticker", "")).split(" ")[0].replace("📡", "").strip().upper()
        donde = "tu cartera" if tk_a in en_cart or tk_a[:-1] in en_cart else "tu lista" if a.get("tipo") in ("radar", "anticipo", "lista") or "radar" in str(a.get("ticker", "")) else "lo tuyo"
        # 27/11: el Vigía habla de la mesa (un agente callado), no de tus papeles
        titulo = f"🔧 Ronda {hora}: aviso de la mesa" if a.get("tipo") == "agente_mudo" else f"🔔 Ronda {hora}: novedad en {donde}"
        return completo({"fecha": hoy.isoformat(), "hora": hora, "nivel": "novedad",
                "titulo": titulo,
                "texto": corto(linea(a)) + (f" (+{len(otras) - 1} más)" if len(otras) > 1 else "")},
                        "\n\n".join(linea(x) for x in otras))
    # sin cambios: se decidió no invertir; el porqué en una línea
    if cupo <= 0:
        porque = "ya se usó el cupo de propuestas de hoy"
    elif not debatidos:
        ok = sum(1 for e in evaluados if (e.get("riesgo") or {}).get("ok"))
        porque = (f"de {len(evaluados)} candidatos, ninguno juntó votos suficientes para ir al Comité" if evaluados
                  else "ningún papel dio señales de compra claras") if not ok else \
                 f"{ok} candidato{'s' if ok > 1 else ''} pasaron el filtro de riesgo pero ya se habían descartado hoy"
    elif not elegidos:
        tks = ", ".join(e["ticker"] for e in debatidos[:3])
        porque = f"el Comité votó {tks} y no aprobó ninguno"
    else:
        tks = ", ".join(e["ticker"] for e in elegidos[:3])
        # 24/11 (Clau): el motivo de cada uno, con números, en vez de "precio o números"
        det = " · ".join(f"{e['ticker']} {e.get('frio_corto') or 'precio o números'}" for e in elegidos[:3])
        porque = f"el Comité aprobó {tks} pero la revisión en frío no acompañó. {det}"
    clima = ctx.extra.get("clima_estado")
    rp = (ctx.riesgo_pais or {}).get("valor")
    marco = ", ".join(x for x in [f"clima {clima}" if clima else "", f"riesgo país {rp:,.0f}".replace(",", ".") if rp else ""] if x)
    texto = f"Se decidió no invertir: {porque}." + (" Lo tuyo, sin alarmas." if cartera and not sin_revisar else "") \
            + (f" Miró {n_mira} papeles" + (f"; {marco}." if marco else ".") if n_mira else "")
    out = {"fecha": hoy.isoformat(), "hora": hora, "nivel": "sin_cambios", "titulo": f"✅ Ronda {hora}: sin cambios", "texto": corto(texto, 700 if " · " in texto else 220)}
    return completo(out, texto)


def _buen_dia(ctx, cartera, eventos, hoy) -> dict:
    """Aviso de arranque: la mesa ya está mirando el mercado, cómo abrió lo tuyo y qué hay hoy."""
    ar = lambda x, d=0: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    p = []
    rp, rpa = (ctx.riesgo_pais or {}).get("valor"), ctx.riesgo_pais_ayer
    clima = ctx.extra.get("clima_estado")
    p.append(f"Clima {clima}" if clima else "")
    if rp:
        p.append(f"riesgo país {ar(rp)}" + (f" (ayer {ar(rpa)})" if rpa else ""))
    linea1 = ", ".join(x for x in p if x)
    mios = []
    for c in cartera or []:
        t = ctx.titulo(str(c.get("ticker") or "").upper()) or {}
        if t.get("grupo") in ("acciones", "cedears") and t.get("variacion") is not None:
            mios.append(f"{c['ticker']} {'+' if t['variacion'] >= 0 else ''}{ar(t['variacion'], 1)}%")
    hoy_ev = [e for e in eventos or [] if e.get("fecha") == hoy.isoformat() and e.get("tipo") in ("balance", "dato", "licitacion", "cobro", "dividendo")]
    ev_txt = "; ".join(str(e.get("nombre") or e.get("ticker") or e.get("tipo"))[:70] for e in hoy_ev[:4])
    texto = (f"Arrancó la mesa: ya está mirando el mercado. {linea1}." if linea1 else "Arrancó la mesa: ya está mirando el mercado.") \
        + (f" Lo tuyo al abrir: {', '.join(mios)}." if mios else "") \
        + (f" Hoy: {ev_txt}." if ev_txt else "") \
        + " Revisa cada 5 a 10 minutos hasta las 17 y te avisa si hay algo."
    return {"fecha": hoy.isoformat(), "hora": ctx.hora, "ticker": "☀️ Buen día", "tipo": "buen_dia", "texto": texto}


def _asimetria(ctx, cartera, hoy, almacen=None) -> dict | None:
    """12/11: agente asimétrico (bonos en dólares: cuánto ganás si sale bien vs cuánto perdés si sale mal)."""
    try:
        from .agentes import asimetria as _asi
        from .datos.eventos import flujos_bonos
        fl_ = flujos_bonos(almacen)
        # 16/11: además de la lista fija, todos los soberanos en dólares que trae BYMA (provincias incluidas)
        bases = list(dict.fromkeys(_asi.BASES + sorted(k for k, v in fl_.items() if v.get("fuente") == "BYMA" and not v.get("base")
                                                       and v.get("segmento") == "sob" and str(v.get("moneda") or "").upper() == "USD")))
        panel = {}
        for b in bases:
            for suf in ("C", "D"):
                t = ctx.titulo(b + suf) or {}
                if t.get("ultimo"):
                    panel[b + suf] = [t["ultimo"]]
        return _asi.tabla(panel, fl_, hoy, {str(c.get("ticker") or "").upper() for c in cartera}, bases)
    except Exception as ex:
        print(f"[asimetria] {ex}")
        return None


SUBYACENTES_OPC = ["GGAL", "YPFD", "PAMP", "TXAR", "COME"]


def _mesa_opciones(ctx, almacen, iol, hoy, cartera, opinion, por_ticker, reg, cada30: bool, simular: bool) -> dict | None:
    """Mesa de Opciones (en papel): cada 30 minutos con el mercado abierto. ~1 consulta por ronda + 15 por día de metadatos."""
    if simular or not iol:
        return almacen.get("opciones/estado") if not simular else None
    guard = almacen.get("opciones/estado") or {}
    if not cada30 or not ("11:00" <= ctx.hora <= "17:00"):
        return guard or None
    try:
        from .agentes import opciones as OP
        meta_k = f"opciones/meta/{hoy.isoformat()}"
        meta = almacen.get(meta_k) or {}
        mios = {str(c.get("ticker", "")).upper(): int(float(c.get("cantidad") or 0)) for c in cartera}
        subs = list(SUBYACENTES_OPC)
        faltan = [t for t in subs if t not in (meta.get("_hechos") or [])]
        for t in faltan[:15]:
            try:
                meta.update(OP.metadatos(iol.opciones(t)))
            except Exception as ex:
                print(f"[opciones] meta {t}: {ex}")
            meta.setdefault("_hechos", []).append(t)
        almacen.put(meta_k, meta)
        d = iol._get("/api/v2/Cotizaciones/Opciones/Todas/argentina", "opciones")
        panel = d.get("titulos", d) if isinstance(d, dict) else d
        meta_ = {k: v for k, v in meta.items() if k != "_hechos"}
        r = 0.20
        papeles, cads = [], {}
        for t in subs:
            ti = ctx.titulo(t) or {}
            spot = ti.get("ultimo")
            if not spot:
                continue
            cad = OP.cadena(meta_, panel, t, float(spot), hoy, r)
            if not cad:
                continue
            cads[t] = (float(spot), cad)
            cierres = [v["cierre"] for v in (ctx.cache.velas(t) if ctx.cache else []) if v.get("cierre")]
            op_ = (opinion or {}).get(t)
            if not op_:
                ss = por_ticker.get(t, [])
                pj = puntaje_ticker(ss, reg, ctx) if ss else 0
                op_ = {"veredicto": "a favor" if pj >= 0.5 else "en contra" if pj <= -0.5 else "neutral"}
            papeles.append(OP.comite(t, float(spot), cad, cierres, mios.get(t, 0), op_))
        papel = almacen.get("opciones/papel") or []
        for c_ in papeles:
            for idea in c_["ideas"]:
                if idea["aprobada"]:
                    papel = OP.abrir_papel(papel, idea, c_["ticker"], hoy, ctx.hora)
        precios = {x.get("simbolo"): x for x in panel or []}
        def _precio(sym):
            x = precios.get(sym) or {}; pu = x.get("puntas") or {}
            return ((pu.get("precioCompra") or 0) + (pu.get("precioVenta") or 0)) / 2 if pu.get("precioCompra") and pu.get("precioVenta") else x.get("ultimoPrecio")
        papel = OP.valuar_papel(papel, _precio, lambda tk: (ctx.titulo(tk) or {}).get("ultimo"), hoy)
        almacen.put("opciones/papel", papel)
        termo = None
        try:  # 17/12: Termómetro de Opciones (sombra): IV, miedo y la IV para Colas, sin consultas nuevas
            from .agentes import termometro_opciones as TO
            hist_t = almacen.get("opciones/termometro_hist") or []
            termo = TO.termometro(cads, hist_t, hoy)
            almacen.put("opciones/termometro_hist", TO.registrar(hist_t, termo))
            TO.cargar(termo, hoy)
        except Exception as ex:
            print(f"[termometro] {ex}")
        guard = {"fecha": hoy.isoformat(), "hora": ctx.hora, "papeles": papeles, "papel": papel[-30:],
                 "resultado_papel": round(sum(p.get("resultado") or 0 for p in papel), 2), "termometro": termo}
        almacen.put("opciones/estado", guard)
        return guard
    except Exception as ex:
        print(f"[opciones] {ex}")
        return guard or None


def _graficos(ctx, cartera: list[dict], seg: dict, proy: dict | None = None, almacen=None) -> dict:
    """Velas de un año y niveles (máx/mín, soportes, resistencias, línea de tendencia, tu plan) de cada papel de tu cartera."""
    from .agentes import grafico
    out, ops = {}, []
    try:  # 23/12: tus compras y ventas anotadas, para marcarlas
        ops = (almacen.get("usuario/operaciones") if almacen else None) or []
    except Exception as ex:
        print(f"[gráfico] operaciones: {type(ex).__name__}")
    for pos in cartera:
        tk = str(pos.get("ticker", "")).upper()
        t = ctx.titulo(tk) or {}
        if not tk or t.get("grupo") in ("ons", "soberanos", "letras", "bonos", "cauciones") or not ctx.cache:
            continue
        try:
            g = grafico.armar(ctx.cache.velas(tk), t.get("ultimo") or 0, pos, (seg or {}).get(tk), (proy or {}).get(tk), ops)
            if g:
                out[tk] = g
        except Exception as ex:
            print(f"[gráfico] {tk}: {ex}")
    return out


def _lectura_alarma(ctx: Contexto, tk: str) -> str:
    """24/11 (NVDA: la alarma de US$150 decía "no es momento de entrar", escrito una semana antes, y sonó justo en el piso):
    cuando suena una alarma de Mi lista, la mesa mira el papel EN ESE MOMENTO con la ficha en frío y recién ahí opina."""
    try:
        from .agentes import ficha_frio, estructura
        t = ctx.titulo(tk) or {}
        pr, velas = t.get("ultimo"), (ctx.cache.velas(tk) if ctx.cache else []) or []
        if not pr or len(velas) < 80:
            return "La mesa no tiene historia suficiente de este papel para opinar: revisalo antes de decidir."
        atr = sum((v.get("maximo") or 0) - (v.get("minimo") or 0) for v in velas[-14:]) / 14
        dist = min(0.15, max(0.06, 2.5 * atr / pr))
        plan = {"ticker": tk, "entrada": pr, "stop": pr * (1 - dist), "objetivo": pr * 1.15}
        est = estructura.leer(velas[-300:], pr, t.get("grupo")) or {}
        f = ficha_frio.ficha(velas[-400:], pr, plan, est, [], t.get("grupo"))
        if not f:
            return "La mesa no pudo revisarlo ahora: miralo antes de decidir."
        if f.get("veredicto") == "acompañan":
            return f"La mesa lo mira ahora: ✅ los números acompañan a {_ar(pr)} (alarma de venta sugerida {_ar(plan['stop'])}, -{dist * 100:.0f}%)."
        return "La mesa lo mira ahora: ⏸ todavía no. " + ficha_frio.motivo_corto(f, None, pr) + "."
    except Exception as ex:
        print(f"[alarma lista] {tk}: {ex}")
        return "La mesa no pudo revisarlo ahora: miralo antes de decidir."


def _alertas_niveles(ctx: Contexto, lista: list[dict], almacen, simular: bool, de_lista: set[int] | None = None,
                     analisis=None) -> list[dict]:
    """Alertas de nivel que cargás en la app para cada favorito: "avisame si baja de X / sube de Y",
    en pesos (precio de BYMA) o en dólares (precio de la acción en EE.UU., para CEDEARs). Cada una avisa una vez.
    24/11: las de Mi lista (papeles que no tenés) no traen un veredicto escrito de antemano: al sonar, la mesa corre
    la ficha en frío con el precio de ese momento (_lectura_alarma). Las de tu cartera siguen con su nota (alarma de venta)."""
    items = [(it, al) for it in lista for al in (it.get("alertas") or []) if al.get("id") and al.get("nivel")]
    if not items:
        return []
    disparadas = almacen.get("alertas/disparadas") or {}
    usd_tks = {it["ticker"][:-1] if it["ticker"][-1:] in ("D", "C") and ctx.titulo(it["ticker"][:-1]) else it["ticker"]
               for it, al in items if al.get("moneda") == "USD" and (al["id"] not in disparadas or _segunda_pendiente(disparadas.get(al["id"])))}
    vivo = {} if simular or not usd_tks else gratis.yahoo_varios(list(usd_tks), prepost=False)
    out, cambio = [], False
    for it, al in items:
        tk = it["ticker"]
        nivel = float(al["nivel"])
        previa = disparadas.get(al["id"])
        if previa:
            # 03/12: si el supervisor no dio el ok, la mesa vuelve a analizar (una vez) si baja hasta la segunda línea
            if not _segunda_pendiente(previa):
                continue
            nivel = float(previa["segunda"])
        if al.get("moneda") != "USD" and (ctx.hora or "11:00") < "11:00":
            continue  # 25/11: antes de las 11 el precio de BYMA es el de ayer ("bajó de $7.000 (ahora $7.000)" a las 10:45)
        if al.get("moneda") == "USD":
            base = tk[:-1] if tk[-1:] in ("D", "C") and ctx.titulo(tk[:-1]) else tk
            p = (vivo.get(base) or {}).get("precio")
            lo = hi = p
            mon = "US$ "
        else:
            t = ctx.titulo(tk) or {}
            p = t.get("ultimo")
            lo, hi = t.get("minimo") or p, t.get("maximo") or p
            if al.get("creada") == ctx.fecha.isoformat():
                lo = hi = p  # 25/11: METR, alarma subida a 1.737,5 a las 14:20 sonó con el mínimo de las 13:10 ("bajó de 1.737,50 (ahora 1.801)")
            mon = "$"
        if not p:
            continue
        toca = lo <= nivel if al.get("tipo") == "baja" else hi >= nivel
        if toca:
            if previa:
                previa["segunda_avisada"] = {"fecha": ctx.fecha.isoformat(), "hora": ctx.hora, "precio": round(p, 4)}
            else:
                disparadas[al["id"]] = {"fecha": ctx.fecha.isoformat(), "hora": ctx.hora, "precio": round(p, 4)}
            cambio = True
            plan_al = _alarma_del_plan(it, almacen) if al.get("tipo") == "baja" and alarma_subida(al) else None
            if de_lista and id(it) in de_lista:
                extra = " " + (_lectura_alarma(ctx, tk) if not simular else "")
            elif plan_al and p > plan_al:
                # 02/12 (METR "Stop (lo subiste el 30/11): salir" con la alarma del plan en 1.252,5): la alarma subida a mano
                # para asegurar ganancia no es la del plan. Avisa, pero para revisar, no para salir.
                cuando = str(al.get("creada") or "")[8:10] + "/" + str(al.get("creada") or "")[5:7] if al.get("creada") else ""
                extra = (f" Es la alarma que subiste{' el ' + cuando if cuando else ''}; la del plan es {mon}{_ar(plan_al)}."
                         " Revisá si querés asegurar la ganancia o seguir con el plan.")
            elif al.get("tipo") == "baja":
                # 03/12 (DGCU2 "Stop (lo subiste el 03/12): salir."; Clau: "antes de salir merece un análisis detallado de
                # todos los agentes y ok del supervisor, y aviso con o sin ok, pero no salir y listo"): ninguna alarma de venta
                # de tu cartera dice "salir" sola. La mesa analiza el papel con todos los agentes y el supervisor da o no el ok.
                from .agentes import veredicto_alarma as _va
                try:
                    v = analisis(it, p, nivel) if analisis else _va.analizar(tk, it, p, nivel)
                except Exception as ex_v:
                    print(f"[veredicto alarma] {tk}: {ex_v}")
                    v = None
                if v:
                    plan_txt = (" Es la segunda línea (3% debajo de la alarma de " + mon + _ar(float(al["nivel"])) + "), ya sin otra revisión: decidís vos."
                                if previa else " Es la alarma de tu plan para dejar correr." if al.get("dejar_correr") else
                                " Es la alarma de venta de tu plan.")
                    if previa and v.get("segunda"):
                        v["texto"] = v["texto"].replace(f" Si baja a {_va._p(v['segunda'])}, la mesa vuelve a analizar y te avisa.", "")
                    extra = f" {v['corto']}.{plan_txt} {v['texto']}"
                    if v.get("segunda") and not previa:
                        disparadas[al["id"]]["segunda"] = v["segunda"]
                else:
                    extra = " La mesa no pudo analizarlo ahora: revisalo antes de vender (la alarma sola no alcanza)."
            else:
                extra = f" {al['nota']}" if al.get("nota") else ""
            out.append({"fecha": ctx.fecha.isoformat(), "hora": ctx.hora, "ticker": tk, "id": al["id"],
                        "texto": (f"🔔 {tk} {'bajó de' if al.get('tipo') == 'baja' else 'superó'} {mon}{_ar(nivel)} (ahora {mon}{_ar(p)})."
                                  + extra).rstrip()})
    if cambio and not simular:
        almacen.put("alertas/disparadas", disparadas)
    return out


CAIDA_FUERTE = -8.0  # % en el día: dispara el análisis en el momento (no vende solo)


def _alarma_tocada(c: dict, t: dict, g: dict) -> tuple[float, bool] | None:
    """(nivel, la cargaste vos) si el precio está en la alarma o debajo; sin alarma cargada, el piso que usa la mesa. Nada si decidiste no vender ese papel (largo plazo, recuperar o mantener)."""
    from .agentes import veredicto_alarma as va
    from .agentes.recorrido import medir
    d = medir(c, t.get("ultimo"), {"piso": (g or {}).get("piso")})
    if not d or not d["tocada"] or c.get("largo_plazo") or c.get("mantener_decidido") or va.esperando(c, d["precio"]):
        return None
    return d["alarma"], d["alarma_origen"] == "cargada"


CLAVE_ALARMAS = "cartera/alarmas_avisadas"


def _avisos_alarma(almacen, tocadas: dict, precios: dict, vender_ok: set, hoy, hora: str) -> list[dict]:
    """27/12 (Clau pidió volver a recibirlos; estaban apagados desde el 03/12): un aviso por cada alarma de venta que cargaste y tocó, con lo
    que dice la mesa en esa misma ronda (el mismo veredicto que la tarjeta). Avisa una sola vez por nivel; si movés la alarma, vuelve a avisar.
    El piso que usa la mesa cuando no hay alarma cargada no avisa. No vende: decidís vos."""
    from .agentes import veredicto_alarma as va
    ya = almacen.get(CLAVE_ALARMAS) or {}
    out, nuevos = [], dict(ya)
    for tk, (nivel, v) in tocadas.items():
        if (ya.get(tk) or {}).get("nivel") == nivel:
            continue
        dice = "La mesa confirma vender." if tk in vender_ok or v["veredicto"] == "salir" else "La mesa no confirma vender: decidís vos."
        out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": f"{tk} (tocó tu alarma)", "tipo": "alarma",
                    "texto": f"🔔 Tocó tu alarma de venta ({va._p(nivel)}): ahora {va._p(precios[tk])}. {dice} {v['texto']}"})
        nuevos[tk] = {"nivel": nivel, "fecha": hoy.isoformat(), "hora": hora}
    if out:
        almacen.put(CLAVE_ALARMAS, nuevos)
    return out


def _veredictos_cartera(ctx, almacen, cartera, hoy, seg_cartera, avisos_cartera, est, ia, simular, faltan: list[str] | None = None):
    """03/12 (Clau: "no me interesan mis alarmas, me interesa el análisis diario de todos los analistas más las noticias
    que pueden influir"). Para cada acción o CEDEAR que tenés:
    - todas las rondas: "Decidir" ya no sugiere subir alarmas, y no pide vender si el análisis (analistas + noticias, con
      el supervisor) no da el ok para salir;
    - una vez por día, desde las 13:00 (con precios reales): veredicto del día de cada papel, con debate (IA si hay),
      balance y Buffett. Avisa con el resumen;
    - en cualquier ronda desde las 11: un hecho grave de la empresa o una caída de más de 8% en el día dispara el
      análisis de ese papel en el momento (una vez por día).
    Devuelve (avisos_cartera filtrados, avisos nuevos)."""
    from .agentes import veredicto_alarma as va
    hora = ctx.hora or ""
    tks = {}
    for c in cartera or []:
        tk = str(c.get("ticker", "")).upper()
        t = ctx.titulo(tk) or {}
        if t.get("ultimo") and (t.get("grupo") in ("acciones", "cedears") or tk in (seg_cartera or {})):
            tks[tk] = (c, t)
    # 1) la sugerencia de cada ronda: sin alarmas y sin vender sin el ok del supervisor
    rapido = {tk: va.diario(tk, c, float(t["ultimo"]), est) for tk, (c, t) in tks.items()}
    vender_ok, tocadas = set(), {}
    for tk, g in (seg_cartera or {}).items():
        v = rapido.get(tk)
        if not v:
            continue
        if g.get("sugerida") == "subir_stop" or (g.get("sugerida") in ("vender_mitad", "vender_todo") and v["veredicto"] != "salir"):
            antes = g.get("sugerida")
            g["sugerida"] = "mantener"
            g["por_que"] = v["texto"] + (" (las reglas pedían vender, pero los analistas y las noticias no lo confirman)"
                                         if antes != "subir_stop" else "")
            for o in g.get("opciones") or []:
                o["sugerida"] = o.get("accion") == "mantener"
            g["titular"] = "MANTENER · " + v["linea"].split(". ", 1)[1].rstrip(".")
            g["color"] = "verde"
        elif g.get("sugerida") in ("vender_mitad", "vender_todo"):
            vender_ok.add(tk)
            g["por_que"] = (g.get("por_que") or "") + " " + v["texto"]
        # 27/12 (Clau: "que ninguna enseñanza se oponga a otra"): con la alarma tocada la tarjeta quedaba en verde y decía MANTENER, sin
        # nombrar la alarma. La decisión sigue siendo de la mesa y tuya; ahora se ve que tocó.
        toco = _alarma_tocada(tks[tk][0], tks[tk][1], g)
        if toco and toco[1] and hora >= "11:00":
            tocadas[tk] = (toco[0], v)
        if toco and tk not in vender_ok and hora >= "11:00":
            niv, tuya = toco
            g["alarma_tocada"], g["color"] = niv, "amar"
            g["titular"] = f"TOCÓ {'TU ALARMA' if tuya else 'EL PISO DE LA MESA'} ({va._p(niv)}) · la mesa no confirma vender: decidís vos"
            g["por_que"] = f"⚠️ El precio está en {'la alarma de venta' if tuya else 'el piso que usa la mesa'} ({va._p(niv)}) o debajo. " + (g.get("por_que") or v["texto"])
    base = lambda a: str(a.get("ticker", "")).split(" ")[0].upper()
    avisos_cartera = [a for a in avisos_cartera or [] if not ("(" in str(a.get("ticker", "")) and base(a) in rapido and base(a) not in vender_ok)]
    if simular or hora < "11:00":
        return avisos_cartera, []
    avisos_cartera += _avisos_alarma(almacen, tocadas, {tk: float(t["ultimo"]) for tk, (_, t) in tks.items()}, vender_ok, hoy, hora)
    dia = almacen.get("cartera/veredicto_dia") or {}
    if dia.get("fecha") != hoy.isoformat():
        dia = {"fecha": hoy.isoformat(), "hecho": False, "disparos": {}, "ver": {}}
    dia.setdefault("disparos", {}), dia.setdefault("ver", {})
    out = []

    def completo(tk, motivo=""):
        c, t = tks[tk]
        ex = va.extras_de(almacen, tk, hoy)
        deb = va.armar_debate(tk, c, est, ex, ia)
        return va.diario(tk, c, float(t["ultimo"]), est, ex, deb, motivo)
    # 2) en CADA ronda (03/12, Clau: "si a las 13:15 sale una noticia y me la avisan a las 15, ahí perdí"): cualquier
    #    noticia nueva de la empresa (a favor o en contra), una caída fuerte, o que el análisis pase a SALIR, se analiza
    #    completo y se avisa en el momento. Cada noticia una sola vez; cada cambio de veredicto una vez por día.
    recuperadas, vendidas, analisis_ve = [], [], {}
    for tk, (c, t) in tks.items():
        # 03/12 (Clau, BBAR: "la mantengo hasta recuperar, pero si el análisis de ese día es bueno para tenerla seguimos
        # como con el resto"): el día que recupera la compra, análisis completo y aviso; desde ahí sigue como las demás.
        lado = va.vender_en(c, float(t["ultimo"]))
        if lado and "ve_mantener" in dia["disparos"].get(tk, ""):
            continue  # hoy ya llegó al precio y la mesa dijo mantener: se vuelve a analizar mañana (o en el veredicto del día)
        if lado:
            # 17/12 (Clau: "las que sean para vender aparezcan, siempre y cuando analices previamente si las condiciones del
            # mercado lo consideran; en caso de mantener no hace nada"): llegar al precio no alcanza. Analiza la mesa entera
            # (sin la decisión vieja de mantener ni la espera de recuperar, que esta marca reemplaza): solo si NO dice
            # mantener sale el VENDER y el papel pasa al cuadro "Para vender" de la app.
            m_ = c.get("vender_en") or {}
            c_an = {k: v_ for k, v_ in c.items() if k not in ("vender_en", "mantener_decidido", "hasta_recuperar")}
            ex_ = va.extras_de(almacen, tk, hoy)
            v = va.diario(tk, c_an, float(t["ultimo"]), est, ex_, va.armar_debate(tk, c_an, est, ex_, ia), "")
            cuanto = va._p(float(t["ultimo"]))
            llego = (f"llegó al rebote que esperabas ({va._p(m_['sube'])})" if lado == "sube" else f"cayó al piso de {va._p(m_['baja'])}")
            analisis_ve[tk] = {"fecha": hoy.isoformat(), "hora": hora, "precio": float(t["ultimo"]), "lado": lado,
                               "veredicto": v["veredicto"], "linea": v["linea"]}
            if v["veredicto"] == "mantener":
                dia["disparos"][tk] = dia["disparos"].get(tk, "") + "|ve_mantener"
                continue
            txt = (f"🚨 VENDER {tk}: está en {cuanto}, {llego}, y la mesa lo confirma "
                   f"({'ve motivos para salir' if v['veredicto'] == 'salir' else 've más en contra que a favor'})."
                   + (f" {m_['motivo']}" if m_.get("motivo") else "") + " Lo que ve la mesa hoy: " + v["texto"])
            out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": f"{tk} (VENDER)", "tipo": "veredicto", "texto": txt})
            dia["ver"][tk] = "salir"
            vendidas.append(tk)
            continue
        rec = va.precio_recupero(c)
        if rec and float(t["ultimo"]) >= rec:
            c_ = {k: v for k, v in c.items() if k != "hasta_recuperar"}
            tks[tk] = (c_, t)
            v = completo(tk, f"🎯 Recuperó tu compra ({va._p(rec)}). Como decidiste, desde hoy sigue como el resto de la cartera."
                             " La mesa la analizó ahora:")
            dia["ver"][tk] = v["veredicto"]
            out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": f"{tk} (recuperó)", "tipo": "veredicto",
                        "texto": ("🚨 " if v["veredicto"] == "salir" else "🎯 ") + v["texto"]})
            recuperadas.append(tk)
            continue
        motivos = []
        if t.get("variacion") is not None and float(t["variacion"]) <= CAIDA_FUERTE and "caida" not in dia["disparos"].get(tk, ""):
            motivos.append(("caida", f"Cae {va._m(float(t['variacion']), 1)}% en el día."))
        for s_ in est.get("senales") or []:
            if (s_.get("ticker") in (tk, va._base(tk)) and s_.get("agente") in ("hechos_emisor", "noticias", "calificadoras")
                    and abs(s_.get("direccion") or 0) and (s_.get("fuerza") or 0) >= 0.4):
                k = "n:" + str(s_.get("texto") or "")[:50]
                if k not in dia["disparos"].get(tk, ""):
                    motivos.append((k, ("🔴 " if (s_.get("direccion") or 0) < 0 else "🟢 ") + "Noticia nueva: " + str(s_.get("texto") or "")[:160]))
        if rapido.get(tk, {}).get("veredicto") == "salir" and "salir" not in dia["disparos"].get(tk, "") and dia["ver"].get(tk) != "salir":
            motivos.append(("salir", "Los analistas pasaron a ver motivos para salir."))
        if not motivos:
            continue
        v = completo(tk, " ".join(m for _, m in motivos) + " La mesa lo analizó ahora:")
        dia["disparos"][tk] = dia["disparos"].get(tk, "") + "|" + "|".join(k for k, _ in motivos) + ("|salir" if v["veredicto"] == "salir" else "")
        dia["ver"][tk] = v["veredicto"]
        out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": f"{tk} (análisis)", "tipo": "veredicto",
                    "texto": ("🚨 " if v["veredicto"] == "salir" else "🧑‍⚖️ ") + v["texto"]})
    # 3) veredicto del día, una vez, desde las 13:00
    if hora >= "13:00" and not dia.get("hecho") and tks:
        vs = sorted((completo(tk) for tk in tks), key=lambda v: {"salir": 0, "atento": 1, "mantener": 2}[v["veredicto"]])
        dia["hecho"], dia["ver"] = True, {v["ticker"]: v["veredicto"] for v in vs}
        salir = [v["ticker"] for v in vs if v["veredicto"] == "salir"]
        cab = (f"🚨 Salir: {', '.join(salir)}." if salir else "Todo para mantener." if not faltan else "Lo que pude revisar, para mantener.")
        if faltan:  # 22/12
            cab = f"⚠️ Sin precio, no los pude revisar: {', '.join(faltan)}. " + cab
        out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": "🧑‍⚖️ Veredicto del día", "tipo": "veredicto",
                    "texto": (cab + " " + " ".join(("🚨 " if v["veredicto"] == "salir" else "👀 " if v["veredicto"] == "atento" else "• ")
                                                    + (v["texto"] if v["veredicto"] != "mantener" else v["linea"]) for v in vs))[:6000]})
    # 4) 05/12 (Clau: "un día antes con el cierre me gustaría saber si tengo que salir de algún activo, y si al día
    #    siguiente cambió algo con la apertura me frenás y me decís no vendas, o si no vendé hoy a tanto"):
    #    al cierre, aviso de salida para mañana; a la apertura siguiente, confirmación con precio o freno.
    try:
        out += _salida_anticipada(almacen, tks, rapido, completo, dia, hoy, hora)
    except Exception as ex:
        print(f"[salida anticipada] {ex}")
    if recuperadas:  # se saca la marca de la cartera guardada: desde ahora la decide el análisis de cada día
        try:
            cart = almacen.get("usuario/cartera") or []
            for x in cart:
                if str(x.get("ticker", "")).upper() in recuperadas and x.get("hasta_recuperar"):
                    x.pop("hasta_recuperar", None)
                    x["recuperada"] = hoy.isoformat()
            almacen.put("usuario/cartera", cart)
        except Exception as ex:
            print(f"[recuperó] {ex}")
    if vendidas or analisis_ve:  # el VENDER se avisa una vez: la marca pasa a `vender_avisado` (la posición queda hasta que la
        try:                     # cargues vendida y se ve en el cuadro "Para vender"); si la mesa dijo mantener, queda anotado
            cart = almacen.get("usuario/cartera") or []
            for x in cart:
                tk_ = str(x.get("ticker", "")).upper()
                if tk_ in vendidas and x.get("vender_en"):
                    x["vender_avisado"] = {**x.pop("vender_en"), "fecha": hoy.isoformat(), "hora": hora,
                                           "analisis": analisis_ve.get(tk_)}
                elif tk_ in analisis_ve and x.get("vender_en"):
                    x["vender_en"]["analisis"] = analisis_ve[tk_]
            almacen.put("usuario/cartera", cart)
        except Exception as ex:
            print(f"[vender en] {ex}")
    if out or analisis_ve or dia.get("cierre_hecho"):
        almacen.put("cartera/veredicto_dia", dia)
    return avisos_cartera, out


HORA_PREAVISO = "16:40"     # última hora de rueda: con el precio casi de cierre
HORA_CONFIRMA = "11:05"     # el mercado abre a las 11: primera ronda con precios de hoy
CLAVE_SALIDA_MANANA = "cartera/salida_manana"


def _quiere_salir(v: dict) -> bool:
    """Salir solo con el ok del supervisor, o porque vence el plazo y nadie le ve más recorrido (el plan era salir ahí).
    11/12: nunca si el auditor lo frenó."""
    if (v.get("auditor") or {}).get("frena"):
        return False
    return v.get("veredicto") == "salir" or ((v.get("juicio") or {}).get("juicio") == "salir_al_vencer" and not v.get("motivos_seguir"))


def _salida_anticipada(almacen, tks: dict, rapido: dict, completo, dia: dict, hoy, hora: str) -> list[dict]:
    """Pre-aviso al cierre y confirmación a la apertura del día siguiente. Nunca vende: avisa."""
    from .agentes import veredicto_alarma as va
    out = []
    sm = almacen.get(CLAVE_SALIDA_MANANA) or {}
    # a) a la apertura: ¿sigue en pie lo que se avisó ayer al cierre?
    if (hora >= HORA_CONFIRMA and sm.get("papeles") and sm.get("fecha", "") < hoy.isoformat() and not sm.get("confirmado")
            and sm.get("fecha", "") >= (hoy - timedelta(days=5)).isoformat()):
        lineas = []
        for tk, ayer in sm["papeles"].items():
            if tk not in tks:
                lineas.append(f"• {tk}: ya no está en tu cartera.")
                continue
            c, t = tks[tk]
            v = completo(tk)
            pr = float(t.get("compra") or 0) or float(t["ultimo"])
            cambio = (pr / float(ayer["precio"]) - 1) * 100 if ayer.get("precio") else None
            ab = f" (abrió {'+' if cambio >= 0 else ''}{va._m(cambio, 1)}% contra el cierre de ayer)" if cambio is not None else ""
            if _quiere_salir(v):
                lineas.append(f"✅ {tk}: VENDÉ HOY a ${va._p(pr)} o más (orden límite en la punta compradora de ahora){ab}. "
                              f"Se confirma lo de ayer: {v['linea'].split('. ', 1)[1] if '. ' in v['linea'] else v['linea']}")
            else:
                lineas.append(f"✋ {tk}: NO VENDAS. Cambió con la apertura{ab}: {v['linea'].split('. ', 1)[1] if '. ' in v['linea'] else v['linea']}"
                              + (f" Para seguir: {', '.join(v['motivos_seguir'])}." if v.get("motivos_seguir") else ""))
        sm["confirmado"] = hoy.isoformat()
        almacen.put(CLAVE_SALIDA_MANANA, sm)
        vender = [l.split(":")[0][2:] for l in lineas if l.startswith("✅")]
        cab = f"🔔 Apertura: vendé hoy {', '.join(vender)}." if vender else "🔔 Apertura: no vendas, cambió lo de ayer."
        out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": "🔔 Confirmación de salida", "tipo": "veredicto",
                    "texto": (cab + " " + " ".join(lineas))[:6000]})
    # b) al cierre: ¿de qué conviene salir mañana?
    if hora >= HORA_PREAVISO and not dia.get("cierre_hecho") and tks:
        dia["cierre_hecho"] = True
        cand = [tk for tk, v in rapido.items() if tk in tks and (v.get("veredicto") in ("salir", "atento")
                or (v.get("juicio") or {}).get("juicio") in ("salir", "salir_al_vencer"))]
        papeles, lineas = {}, []
        for tk in cand:
            v = completo(tk)
            if not _quiere_salir(v):
                continue
            papeles[tk] = {"precio": float(tks[tk][1]["ultimo"]), "juicio": (v.get("juicio") or {}).get("juicio"), "veredicto": v["veredicto"]}
            lineas.append(f"🚨 {tk}: " + v["texto"])
        almacen.put(CLAVE_SALIDA_MANANA, {"fecha": hoy.isoformat(), "hora": hora, "papeles": papeles})
        if papeles:
            out.append({"fecha": hoy.isoformat(), "hora": hora, "ticker": "🌇 Salida para mañana", "tipo": "veredicto",
                        "texto": (f"🌇 Con el cierre, conviene salir mañana de: {', '.join(papeles)}. Mañana a la apertura te confirmo: "
                                  "vendé hoy a cuánto, o no vendas si algo cambió. " + " ".join(lineas))[:6000]})
    return out


def _segunda_pendiente(previa) -> bool:
    return bool(isinstance(previa, dict) and previa.get("segunda") and not previa.get("segunda_avisada"))


def alarma_subida(a: dict) -> bool:
    """Alarma de venta subida desde "Decidir" para asegurar ganancia (no la del plan). Las que se suben al llegar al
    objetivo para dejar correr (dejar_correr) son parte del plan: esas sí dicen salir."""
    return "lo subiste" in str(a.get("nota") or "") and not a.get("dejar_correr")


def _alarma_del_plan(it: dict, almacen) -> float | None:
    """La alarma de venta del plan de una posición: la de baja que no se subió a mano desde "Decidir", o el stop de la
    propuesta con la que se compró. None si no hay ninguna."""
    otras = [float(a["nivel"]) for a in it.get("alertas") or []
             if a.get("tipo") == "baja" and a.get("nivel") and not alarma_subida(a)]
    if otras:
        return max(otras)
    pid = it.get("propuesta_id")
    if not pid:
        return None
    try:
        p = next((x for x in almacen.get("registro/propuestas") or [] if x.get("id") == pid), None)
        st = ((p or {}).get("plan") or {}).get("stop")
        return float(st) if st else None
    except Exception:
        return None


def _alertas_lista(ctx: Contexto, lista: list[dict]) -> list[dict]:
    """Alertas propias de Mi lista: precio objetivo tocado."""
    out = []
    for item in lista:
        t = ctx.titulo(item.get("ticker", ""))
        if not t or not t.get("ultimo") or not item.get("precio"):
            continue
        p = float(item["precio"])
        if (t.get("minimo") or t["ultimo"]) <= p <= (t.get("maximo") or t["ultimo"]):
            out.append({"fecha": ctx.fecha.isoformat(), "hora": ctx.hora, "ticker": item["ticker"],
                        "texto": f"{item['ticker']} tocó tu precio {_ar(p)} (último {_ar(t['ultimo'])})."})
    return out

def _senales_ui(senales: list, tope: int = 300) -> list:
    """18/12 (Clau: "¿está ok que haya 16 callados?"): ui/estado guardaba las primeras 300 señales y Fuerza relativa,
    Historiador y Técnico llenaban el cupo (144 + 70 + 37 a las 11:30): Economista, Wall Street, Cripto, Pánico, Noche de
    Nueva York y Anticipo habían hablado y La oficina los mostraba callados. Ahora el cupo se reparte por turnos entre
    los agentes (la más fuerte de cada uno primero), así todos los que hablaron quedan a la vista; el orden se mantiene."""
    if len(senales) <= tope:
        return list(senales)
    por: dict[str, list[int]] = {}
    for i, s in enumerate(senales):
        por.setdefault(s.agente, []).append(i)
    for ag in por:
        por[ag].sort(key=lambda i: -(senales[i].fuerza or 0))
    elegidos: set[int] = set()
    k = 0
    while len(elegidos) < tope:
        vuelta = [ids[k] for ids in por.values() if k < len(ids)]
        if not vuelta:
            break
        elegidos.update(vuelta[: tope - len(elegidos)])
        k += 1
    return [senales[i] for i in sorted(elegidos)]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true")
    ap.add_argument("--simular", action="store_true")
    a = ap.parse_args()
    import traceback
    import faulthandler
    import sys
    # 21/12: las rondas de hoy se cortaban por el tope sin dejar rastro (la salida sale toda al final). Si a los 10 min
    # sigue corriendo, se vuelca dónde está trabada cada parte del programa, antes de que GitHub la corte a los 12.
    faulthandler.dump_traceback_later(600, exit=False, file=sys.stderr)
    try:
        r = correr(a.forzar, a.simular)
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        if r.get("corrio"):
            print(f"::notice::Ronda OK: {r['nuevas']} propuestas, {r['senales']} señales, IOL {r['consumo']['total']}/{r['consumo']['tope']} | {json.dumps(r['diagnostico'], ensure_ascii=False)}")
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        print(f"::error::{type(e).__name__}: {str(e)[:400]} (en {tb.filename.split('/')[-1]}:{tb.lineno})")
        raise
