"""Tareas fuera de la ronda.

python -m mesa.cierre diario         17:10 — velas del día (gratis con el panel), seguimiento, señales, riesgo país
python -m mesa.cierre calificadoras  10:00 — Calificadoras (1 vez por día)
python -m mesa.cierre semanal        viernes — ranking e incentivos
python -m mesa.cierre mensual        1er día hábil — capacitación (queda pendiente de tu aprobación)
python -m mesa.cierre manana         8:15 días hábiles — revisión de tu cartera antes de la apertura (un aviso)
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta

from .agentes import con_ia
from .datos import gratis
from .datos.cache import CacheHistorico
from .datos.consumo import Consumo
from .nucleo import capacitacion
from .nucleo.almacen import almacen_por_defecto
from .nucleo.ia import IA
from .nucleo.registro import Registro
from .nucleo.reloj import ahora, es_dia_habil
from .ronda import cargar_paneles


def anticipo_arg(a, cache, hoy) -> int:
    """Arma la lista del Anticipador ARG (09/12: separada para poder rehacerla, p. ej. tras el cierre de las 2 AM)."""
    try:
        from .agentes import anticipadores as _A
        ma = a.get("anticipo_arg/modelo") or {}
        if ma.get("w"):
            pan = (a.get("ui/panel") or {}).get("titulos") or {}
            acc = {}
            for tk in cache.indice:
                if (pan.get(tk) or [None] * 5)[4] == "acciones":
                    vs = cache.velas(tk)
                    if len(vs) > 120:
                        acc[tk] = [{"fecha": v["fecha"], "c": v["cierre"], "h": v.get("maximo") or v["cierre"], "l": v.get("minimo") or v["cierre"],
                                    "v": v.get("volumen") or 0} for v in vs[-200:] if v.get("cierre")]
            acc = {tk: _A.sin_saltos(f) for tk, f in acc.items()}  # 29/12: una división mal cargada no es una suba ni una baja
            mv = _A.merval_pesos("6mo", a)
            mac = (a.get("macro/series") or {}).get("series") or {}
            ccl_m = mac.get("ccl") or {}
            if str(ma.get("version", "")).startswith("usd"):  # el modelo aprendió en dólares CCL: la lista también
                acc, mv = _A.a_dolares(acc, ccl_m), _A.merval_dolares(mv, ccl_m)
            from .agentes import volatil as _V
            mv_u = mv if str(ma.get("version", "")).startswith("usd") else _A.merval_dolares(mv, ccl_m)
            vh, vpor = _V.hoy_volatil("arg", mv_u, mac.get("riesgo_pais") or {}, (ma.get("volatil") or {}).get("umbral_vol"))
            ma_d = _V.modelo_del_dia(ma, vh)
            la = _A.lista_arg(ma_d, acc, mv, mac.get("riesgo_pais") or {}, ccl_m, hoy.isoformat())
            a.put("anticipo_arg/lista", {"fecha": hoy.isoformat(), "activo": ma.get("activo"), "umbral": ma_d.get("umbral"),
                                         "horizonte": ma.get("horizonte") or 5, "meta": ma.get("meta") or 5.0,
                                         "prueba": ma.get("prueba"), "volatil": _V.estado_lista(ma, vh, vpor),
                                         "lista": [x for x in la if x["prob"] >= (ma_d.get("umbral") or 1)][:10]})
    except Exception as ex:
        print(f"[cierre] anticipador arg: {ex}")
    return len(((a.get("anticipo_arg/lista") or {}).get("lista")) or [])


def sembrar_ratios(cache, precios: dict, iol=None, consumo=None, maximo: int = 15) -> list[str]:
    """Historia para los papeles de los ratios que todavía no tienen: CEDEARs gratis (EE.UU. × CCL), bonos con el
    histórico de MAE y si no data912, acciones con data912 y si no IOL (1 consulta). Hasta `maximo` por día."""
    from .agentes import ratios as _ratios
    hechos = []
    for tk in _ratios.tickers():
        if len(hechos) >= maximo or cache.velas(tk):
            continue
        t = precios.get(tk) or {}
        g = t.get("grupo")
        if g == "cedears":
            cache.asegurar_cedear(tk, t.get("ultimo"))
        elif g in ("soberanos", "bonos", "ons", "letras") or (not g and tk[-1:] in ("D", "C")):
            if not cache.asegurar_mae(tk):
                cache.agregar(tk, gratis.data912_historial("bonds", tk, t.get("ultimo"))[-400:], fuente="data912")
        else:
            cache.agregar(tk, gratis.data912_historial("stocks", tk, t.get("ultimo"))[-400:], fuente="data912")
            if not cache.velas(tk) and iol is not None and consumo is not None and consumo.puede_consultar(1):
                cache.asegurar(tk, 1)
        if cache.velas(tk):
            hechos.append(tk)
    return hechos


_TIPO_912 = {"acciones": "stocks", "cedears": "cedears", "soberanos": "bonds", "bonos": "bonds"}


def completar_ruedas(cache, precios: dict, hoy, almacen=None, dias: int = 15, limite_seg: float = 180) -> dict:
    """22/12: ruedas que faltan en los últimos `dias` corridos (cierres cortados o panel atrasado), gratis, sin IOL.
    26/12: data912 no tiene ~200 CEDEARs (ASML, ARM, GLD...) y les quedaban huecos para siempre: lo que falte sale de BYMA.
    Empieza por lo más operado y tiene tope de tiempo: lo que no entra hoy sigue mañana. No pisa ruedas guardadas."""
    import time
    from .datos import byma
    fin, papeles, ruedas = time.monotonic() + limite_seg, 0, 0
    habiles = [d.isoformat() for d in (hoy - timedelta(days=i) for i in range(1, dias + 1)) if es_dia_habil(d, almacen)]
    for tk in sorted(cache.indice, key=lambda x: -((precios.get(x) or {}).get("monto") or 0)):
        if time.monotonic() > fin:
            break
        t = precios.get(tk) or {}
        tipo, velas = _TIPO_912.get(t.get("grupo")), cache.velas(tk)
        if not tipo or not velas:
            continue
        n = 0
        for fuente in ("data912", "byma"):
            hay = {v["fecha"] for v in velas}
            faltan = {f for f in habiles if f not in hay and f > velas[0]["fecha"]}
            if not faltan:
                break
            if fuente == "data912":
                filas = gratis.data912_historial(tipo, tk, t.get("ultimo"))
            else:
                filas = [v for v in byma.en_escala(byma.historial(tk, hoy - timedelta(days=dias + 20), hoy - timedelta(days=1)), velas).values()
                         if v.get("volumen")]
            nuevas = []
            for v in filas:
                if v["fecha"] not in faltan:
                    continue
                ant = next((x["cierre"] for x in reversed(velas) if x["fecha"] < v["fecha"] and x.get("cierre")), None)
                if ant and 0.6 <= v["cierre"] / ant <= 1.6:  # otra escala o split: no se mezcla
                    nuevas.append(v)
            n += cache.agregar(tk, nuevas, fuente=fuente) if nuevas else 0
            velas = cache.velas(tk)
        papeles, ruedas = papeles + (1 if n else 0), ruedas + n
    return {"papeles": papeles, "ruedas": ruedas}


def diario(simular: bool = False) -> dict:
    a = almacen_por_defecto()
    hoy = ahora().date()
    if not simular and not es_dia_habil(hoy, a):
        return {"corrio": False, "motivo": "día no hábil"}
    try:  # 02/01/2027: en diciembre, los feriados del año que viene (los necesita el reloj del Worker)
        from .nucleo.reloj import preparar_feriados_siguientes
        if not simular:
            preparar_feriados_siguientes(hoy, a)
    except Exception as ex:
        print(f"[cierre] feriados del año que viene: {ex}")
    consumo = Consumo(a)
    iol = None
    if not simular:
        from .datos.iol import IOL
        iol = IOL(consumo, almacen=a)
    paneles = cargar_paneles(iol, consumo, a, simular)
    cache = CacheHistorico(a, iol)
    from .agentes import auditor as _aud_c; _aud_c.FUENTE_VELAS = cache.velas  # 15/12: colas en el auditor
    agregadas = 0
    precios = {}
    for grupo_p, titulos in paneles.items():
        for t in titulos:
            s = t.get("simbolo")
            if not s or not t.get("ultimo"):
                continue
            t.setdefault("grupo", grupo_p)
            precios[s] = t
            # solo se arma vela si el ticker ya tiene historial (no se inflan miles de tickers sin uso)
            if cache.velas(s):
                v = cache.vela_del_dia(t, hoy)
                agregadas += cache.agregar(s, [v]) if v else 0
    # 22/12: las velas del día se guardan YA, antes de los pasos que dependen de fuentes externas lentas
    if not simular:
        cache.guardar()
        print(f"[cierre] velas del día guardadas: {agregadas}")
        try:
            print(f"[cierre] ruedas que faltaban (data912 o BYMA, gratis): {completar_ruedas(cache, precios, hoy, a)}")
            cache.guardar()
        except Exception as ex:
            print(f"[cierre] completar ruedas: {ex}")
    # historial nuevo para los CEDEARs y acciones más operados (máx. 12 por día, cuida el cupo):
    # así Técnico, Historiador y Oportunidades también los analizan
    if iol is not None:
        import re as _re
        simbolos = {t.get("simbolo") for g in ("cedears", "acciones") for t in paneles.get(g, [])}
        es_linea_usd = lambda s: s[-1:] in ("D", "C") and s[:-1] in simbolos  # AAPLD sí; PLD o AMD no
        candidatos = [t for g in ("cedears", "acciones") for t in paneles.get(g, [])
                      if t.get("simbolo") and t.get("monto") and not es_linea_usd(t["simbolo"])
                      and not cache.velas(t["simbolo"])]
        candidatos.sort(key=lambda t: t["monto"], reverse=True)
        # CEDEARs: historial gratis (EE.UU. × CCL), hasta 40 por día. Acciones: IOL, hasta 12 por día.
        nuevos_ced = nuevos_acc = 0
        for t in [t for t in candidatos if t in paneles.get("cedears", [])][:40]:
            cache.asegurar_cedear(t["simbolo"], t["ultimo"])
            nuevos_ced += 1 if cache.velas(t["simbolo"]) else 0
        for t in [t for t in candidatos if t in paneles.get("acciones", [])][:12]:
            if not consumo.puede_consultar(1):
                break
            cache.asegurar(t["simbolo"], 1)
            nuevos_acc += 1 if cache.velas(t["simbolo"]) else 0
        print(f"[cierre] historial nuevo: {nuevos_ced} CEDEARs (gratis) y {nuevos_acc} acciones (IOL)")
    # 21/12: los papeles de los ratios entre pares (ALUA/TXAR, GD30/AL30, AL30/AL30D...) necesitan historia: se siembra una vez
    if not simular:
        try:
            print(f"[cierre] ratios: historia nueva para {sembrar_ratios(cache, precios, iol, consumo)}")
        except Exception as e:
            print(f"[cierre] ratios: {e}")

    # MAE: histórico propio de cierres de bonos/ONs/letras, comparación de cierres con BYMA e historial gratis
    if not simular:
        try:
            from .agentes import mae as _mae
            from .datos.gratis import mae_cierres
            rows = mae_cierres(hoy - timedelta(days=4), hoy)
            nuevos = _mae.guardar_historico(a, rows, set(precios))
            rf = {tk: t for tk, t in precios.items() if t.get("grupo") in _mae.GRUPOS_RF}
            hoy_rows = [{**r, "monto": r.get("volumen")} for r in rows if r["fecha"][:10] == hoy.isoformat()]
            pares = _mae.comparar(rf, hoy_rows)
            if pares:
                comp = a.get("mae/comparacion") or {"dias": []}
                comp["dias"] = [d for d in comp["dias"] if d["fecha"] != hoy.isoformat()][-89:] + [
                    {"fecha": hoy.isoformat(), "resumen": _mae.resumen(pares),
                     "mayores": [p for p in pares if p["liquido"]][:8]}]
                a.put("mae/comparacion", comp)
            sin_hist = sorted((t for t in rf.values() if not cache.velas(t["simbolo"])), key=lambda t: -(t.get("monto") or 0))[:60]
            cargados = sum(1 for t in sin_hist if cache.asegurar_mae(t["simbolo"]))
            print(f"[cierre] MAE: {nuevos} cierres nuevos, {len(pares)} comparados con BYMA, {cargados} historiales gratis")
        except Exception as ex:
            print(f"[cierre] mae: {ex}")

    # Corresponsal: cierra las anotaciones de hace una semana y aprende qué temas anticipan el precio
    if not simular:
        try:
            from .agentes import mundo as _mundo
            log = a.get("mundo/log") or []
            if log:
                quedan, stats = _mundo.evaluar(log, a.get("mundo/stats") or {}, lambda tk: (precios.get(tk) or {}).get("ultimo"), hoy.isoformat())
                if len(quedan) != len(log):
                    a.put("mundo/log", quedan)
                    a.put("mundo/stats", stats)
                print(f"[cierre] corresponsal: {len(log) - len(quedan)} anotaciones evaluadas")
        except Exception as ex:
            print(f"[cierre] mundo: {ex}")

    # Reunión de la mesa: el Jefe y los analistas revisan lo que miraron en la última semana y aprenden
    if not simular:
        try:
            from .agentes import revision as _rev
            panel_ui = (a.get("ui/panel") or {}).get("titulos") or {}
            r = _rev.reunir(a, cache, panel_ui, hoy, 7)
            aj = _rev.ajustes(r)
            # las decisiones de una reunión siguen vigentes hasta su fecha aunque el cálculo del día no las repita
            for k, v in (a.get("revision/ajustes") or {}).items():
                if k not in aj and v.get("hasta", "") >= hoy.isoformat():
                    aj[k] = v
            r["lecciones"] = _rev.lecciones(r)
            r["ajustes"] = aj
            a.put("revision/ultima", r)
            a.put("revision/ajustes", aj)
            print(f"[cierre] reunión: {r['senales']} señales revisadas, {len(aj)} ajustes")
        except Exception as ex:
            print(f"[cierre] reunión: {ex}")

    # calendario de balances y dividendos de EE.UU. para los CEDEARs (gratis, no usa IOL)
    if not simular:
        try:
            from .datos import eventos as ev_mod
            simb = {t.get("simbolo") for t in paneles.get("cedears", []) if t.get("simbolo")}
            cedears = {s for s in simb if not (s[-1:] in ("D", "C") and s[:-1] in simb)}
            ev = ev_mod.eeuu(cedears, hoy, 21)
            a.put("eventos/eeuu", {"fecha": hoy.isoformat(), "eventos": ev})
            print(f"[cierre] eventos EE.UU.: {len(ev)}")
        except Exception as ex:
            print(f"[cierre] eventos EE.UU.: {ex}")

    # datos de Wall Street para el Estratega (gratis): índices + CEDEARs del universo, últimos ~300 días
    if not simular:
        try:
            a.put("wallstreet/datos", _datos_ws(a, paneles, "2y", 300))
        except Exception as ex:
            print(f"[cierre] wall street: {ex}")

    # histórico propio de ADRs: estadística del día con las fotos de cada ronda
    if not simular:
        try:
            from .agentes import adr as _adr
            dia_ui = (a.get("ui/estado") or {}).get("dia") or {}
            fotos = dia_ui.get(f"adr/fotos/{hoy.isoformat()}") or a.get(f"adr/fotos/{hoy.isoformat()}") or []
            ccl_s = ((a.get("macro/series") or {}).get("series") or {}).get("ccl") or {}
            ccl_ant = next((v for f, v in sorted(ccl_s.items(), reverse=True) if f < hoy.isoformat()), None)
            if fotos:
                dia = _adr.estadistica_del_dia(fotos, ccl_ant)
                est = a.get("adr/estadistica") or {"desde": hoy.isoformat(), "dias": 0, "plazos": {}}
                if est.get("ultimo_dia") != hoy.isoformat():
                    est["plazos"] = _adr.acumular(est.get("plazos") or {}, dia)
                    est["dias"] = est.get("dias", 0) + 1
                    est["ultimo_dia"] = hoy.isoformat()
                    a.put("adr/estadistica", est)
                print(f"[cierre] ADR: {len(fotos)} fotos, {dia['30'].get('casos', 0)} casos hoy")
        except Exception as ex:
            print(f"[cierre] adr: {ex}")

    # Anticipador (días antes): lista de papeles con precursores de suba, para mañana
    if not simular:
        try:
            from .agentes import anticipo as _ant2
            from .datos import gratis as _g2
            mod = a.get("anticipo/modelo") or {}
            if mod.get("w"):
                from concurrent.futures import ThreadPoolExecutor
                uni = _universo_cedears(a)
                with ThreadPoolExecutor(8) as ex:
                    ser = {tk: f for tk, f in zip(uni, ex.map(lambda t: _g2.yahoo_ohlcv(t.replace(".", "-"), "2y"), uni)) if len(f) > 60}
                # Cazador de ganadores: con las mismas velas (2 años) arma la lista del día
                try:
                    from .agentes import ganadores as _gan
                    lg = _gan.lista_hoy({tk: f for tk, f in ser.items() if len(f) > 300})
                    a.put("ganadores/lista", {"fecha": lg[0]["fecha"] if lg else hoy.isoformat(), "lista": lg[:15]})
                except Exception as ex2:
                    print(f"[cierre] ganadores: {ex2}")
                try:  # herramientas profesionales: analistas, insiders y sectores líderes
                    from .agentes import profesionales as _pro
                    pl = _pro.armar_lista(a, list(ser), {tk: f[-1]["c"] for tk, f in ser.items() if f}, hoy)
                    print(f"[cierre] profesionales: {len(pl['lista'])} papeles marcados; sectores líderes {pl['lideres']}")
                except Exception as ex2:
                    print(f"[cierre] profesionales: {ex2}")
                try:  # Anticipador Mundo: lista para los próximos días con lo que pasa en el mundo
                    from .agentes import anticipadores as _A, profesionales as _pro2
                    mm = a.get("anticipo_mundo/modelo") or {}
                    if mm.get("w"):
                        g6 = {k: {f: c for f, c in _g2.yahoo(sym, "6mo")} for k, sym in _A.GLOBALES.items()}
                        e6 = {e: {f: c for f, c in _g2.yahoo(e, "6mo")} for e in _pro2.NOMBRE_SECTOR}
                        sp6 = {f: c for f, c in _g2.yahoo("SPY", "6mo")}
                        vx6 = {f: c for f, c in _g2.yahoo("^VIX", "6mo")}
                        bt6 = {f: c for f, c in _g2.yahoo("BTC-USD", "6mo")}
                        sect = {k: v for k, v in (a.get("profesionales/sectores") or {}).items() if v}
                        from .agentes import volatil as _V
                        vh, vpor = _V.hoy_volatil("mundo", sp6, vx6, (mm.get("volatil") or {}).get("umbral_vol"))
                        mm_d = _V.modelo_del_dia(mm, vh)
                        lm = _A.lista_mundo(mm_d, {tk: f for tk, f in ser.items()}, sp6, vx6, bt6, g6, sect, e6, max(sp6) if sp6 else hoy.isoformat())
                        a.put("anticipo_mundo/lista", {"fecha": hoy.isoformat(), "activo": mm.get("activo"), "umbral": mm_d.get("umbral"),
                                                       "prueba": mm.get("prueba"), "volatil": _V.estado_lista(mm, vh, vpor),
                                                       "lista": [x for x in lm if x["prob"] >= (mm_d.get("umbral") or 1)][:10]})
                except Exception as ex2:
                    print(f"[cierre] anticipador mundo: {ex2}")
                for tk in cache.indice:
                    vs = cache.velas(tk)
                    if tk not in ser and len(vs) > 60 and tk in {t.get("simbolo") for t in paneles.get("acciones", [])}:
                        ser[tk] = [{"fecha": v["fecha"], "c": v["cierre"], "h": v.get("maximo") or v["cierre"],
                                    "l": v.get("minimo") or v["cierre"], "v": v.get("volumen") or 0} for v in vs[-120:]]
                spy = {f: c for f, c in _g2.yahoo("SPY", "3mo")}
                vix = {f: c for f, c in _g2.yahoo("^VIX", "3mo")}
                btc = {f: c for f, c in _g2.yahoo("BTC-USD", "3mo")}
                cm = _ant2.contexto_mkt(max(spy) if spy else hoy.isoformat(), spy, vix, btc)
                from .agentes import volatil as _V
                vh, vpor = _V.hoy_volatil("mundo", spy, vix, (mod.get("volatil") or {}).get("umbral_vol"))
                mod_d = _V.modelo_del_dia(mod, vh)
                lista = _ant2.puntuar(mod_d, ser, cm)
                a.put("anticipo/lista", {"fecha": hoy.isoformat(), "activo": mod.get("activo"), "umbral": mod_d.get("umbral"),
                                         "prueba": mod.get("prueba"), "volatil": _V.estado_lista(mod, vh, vpor),
                                         "lista": [x for x in lista if x["prob"] >= (mod_d.get("umbral") or 1)][:15]})
        except Exception as ex:
            print(f"[cierre] anticipador: {ex}")

    # Anticipador ARG: acciones argentinas con el contexto de acá (Merval, riesgo país, CCL)
    if not simular:
        anticipo_arg(a, cache, hoy)

    # 16/11: cronogramas oficiales de bonos y ONs y dividendos, de BYMA Educa (una vez por día)
    if not simular:
        try:
            from .datos import bymaeduca as _be
            print(f"[cierre] BYMA Educa: {_be.actualizar(a)}")
        except Exception as ex:
            print(f"[cierre] BYMA Educa: {ex}")

    # Renta fija para cobrar: ONs y bonos en dólares con pagos periódicos y su cronograma (29/10)
    if not simular:
        try:
            from .agentes import renta_fija as _rf
            from .datos import cobros as _cob, eventos as _ev
            pan_rf = (a.get("ui/panel") or {}).get("titulos") or {}
            tks_rf = sorted(tk for tk, x in pan_rf.items() if x and len(x) > 4 and x[2] and x[3] and ((x[4] == "ons" and tk.endswith("D"))
                            or (x[4] in ("ons", "letras", "soberanos", "bonos") and not tk.endswith(("D", "C")) and (x[4] != "ons" or (tk[:-1] + "D") not in pan_rf))))
            fl_rf = _cob.asegurar_flujos(a, tks_rf, hoy, maximo=60)
            cal_rf = a.get("calificadoras/ultimo") or {}
            malas_rf = {str(c.get("ticker") or "").upper() for c in cal_rf.get("cambios", []) if int(c.get("dir", 0)) < 0}
            tengo_rf = {str(x.get("ticker", "")).upper() for x in (a.get("usuario/cartera") or [])}
            prop_rf = _rf.proponer(pan_rf, fl_rf, _ev.flujos_bonos(a), hoy, malas_rf, tengo_rf)
            try:  # LECAP y BONCAP (pago único) contra la inflación esperada del REM
                import yaml as _y
                from .nucleo.config import RAIZ as _R
                exp = ((a.get("ministro/series") or {}).get("series") or {}).get("expectativa") or {}
                tabla_l, sin_tasa_l = _rf.actualizar_letras(a, pan_rf, hoy, _y.safe_load((_R / "config" / "lecaps.yaml").read_text(encoding="utf-8")) or {})
                prop_rf["lecaps"] = _rf.lecaps(pan_rf, tabla_l, hoy, exp[max(exp)] if exp else None)
                prop_rf["lecaps_sin_tasa"] = sin_tasa_l
            except Exception as ex2:
                print(f"[cierre] lecaps: {ex2}")
            try:  # 29/12: noticias de quien tiene que pagar (informa y manda al final; no saca a nadie)
                from .agentes import noticias_pagador as _np
                _np.agregar(prop_rf)
            except Exception as ex3:
                print(f"[cierre] noticias de los que pagan: {ex3}")
            try:  # 31/12: bonos de provincias, con visto del supervisor y del auditor; avisa solo si pasan los dos
                from .agentes import provincias as _pro
                from .nucleo.reloj import ahora as _ah
                n_pro = _pro.correr(a, prop_rf, hoy, _ah().strftime("%H:%M"), (a.get("ui/panel") or {}).get("fecha"), malas_rf)
                print(f"[cierre] provincias: {len(prop_rf.get('provincias') or [])} para mirar, {n_pro} avisos")
            except Exception as ex6:
                print(f"[cierre] provincias: {type(ex6).__name__}")
            prop_rf.pop("ons_aptas", None)
            a.put("renta_fija/propuestas", prop_rf)
            try:  # 12/11: dólar, tasas e inflación esperada (banda, dólar futuro, CER contra LECAP)
                from datetime import date as _d
                from .agentes import curvas as _cur
                from .datos import macro_ar as _ma
                fich_cer = a.get("macro/cer_fichas2") or {}
                n_fich = len(fich_cer)
                bonos_cer = _ma.bonos_cer(None, fich_cer)
                if len(fich_cer) != n_fich:
                    a.put("macro/cer_fichas2", fich_cer)
                exp_ = ((a.get("ministro/series") or {}).get("series") or {}).get("expectativa") or {}
                from .nucleo.config import config as _cfg
                cur = _cur.armar(hoy, _ma.bcra_ultimos(), _ma.dolar_futuro(hoy), bonos_cer, _ma.bcra_serie(30, _d(2023, 1, 1)),
                                 prop_rf.get("lecaps") or [], _ma.bcra_serie(27, _d(2025, 1, 1)), _cfg().get("banda") or {},
                                 exp_[max(exp_)] if exp_ else None)
                try:  # 23/12: tabla CER (TIR real, duración, desvío contra vecinos) e historia propia, gratis y sin IOL
                    hist_cer = a.get("macro/cer_historia") or {}
                    cur["tabla_cer"] = _cur.tabla_cer(cur.get("cer") or [], hist_cer, hoy.isoformat())
                    if cur.get("cer"):
                        a.put("macro/cer_historia", _cur.sumar_historia(hist_cer, cur["cer"], hoy.isoformat()))
                except Exception as ex4:
                    print(f"[cierre] tabla CER: {ex4}")
                try:  # 23/12: los 6 pasos de las tasas (Fed, curva, 10 años, prima, crédito, riesgo país). Solo informa.
                    from .agentes import seis_pasos as _sp
                    cur["seis_pasos"] = _sp.correr(hoy)
                except Exception as ex5:
                    print(f"[cierre] 6 pasos: {ex5}")
                a.put("macro/curvas", cur)
            except Exception as ex3:
                print(f"[cierre] curvas: {ex3}")
        except Exception as ex:
            print(f"[cierre] renta fija: {ex}")

    # Fundamentos de los CEDEARs (04/11): P/E, crecimiento, PEG, flujo de caja libre, cíclica. Solo informativo.
    if not simular:
        try:
            from .agentes import fundamentos as _fun
            _fun.actualizar(a, _universo_cedears(a), hoy)
        except Exception as ex:
            print(f"[cierre] fundamentos: {ex}")
        try:  # 20/11: fase de pánico del huevo de Kostolany (para las posiciones de mañana)
            from .agentes import posiciones as _posi
            _posi.preparar_kostolany(a, CacheHistorico(a), hoy)
        except Exception as ex:
            print(f"[cierre] kostolany: {ex}")
        try:  # 20/11: termómetro del ciclo (Marks): miedo o calma con Argentina y EE.UU.
            from .agentes import ciclo as _ciclo
            _t = _ciclo.medir(hoy)
            try:
                _f = _ciclo.forward_politico(a, hoy)
                if _f:
                    _t["forward"] = _f
                    if _t.get("argentina"):
                        _t["argentina"]["texto"] += " " + _f["texto"]
            except Exception as ex_f:
                print(f"[cierre] forward: {ex_f}")
            a.put(_ciclo.CLAVE, _t)
        except Exception as ex:
            print(f"[cierre] ciclo: {ex}")
        try:  # 20/11: el Bibliotecario (Graham: 7 criterios del inversor defensivo y margen de seguridad)
            from .agentes import biblioteca as _bib
            _bib.actualizar(a, _universo_cedears(a), hoy)
        except Exception as ex:
            print(f"[cierre] biblioteca: {ex}")

    # Anticipador: estadística propia (desde el primer precio operable hasta el cierre)
    if not simular:
        try:
            from .agentes import anticipo as _ant
            reg_a = ((a.get("ui/estado") or {}).get("dia") or {}).get(f"anticipo/{hoy.isoformat()}") or {}
            if reg_a:
                dia = _ant.evaluar_dia(reg_a, {tk: t.get("ultimo") for tk, t in precios.items()})
                est = a.get("anticipo/estadistica") or {"desde": hoy.isoformat(), "dias": 0, "plazos": {}}
                if est.get("ultimo_dia") != hoy.isoformat():
                    from .agentes.adr import acumular
                    est["plazos"] = acumular(est.get("plazos") or {}, dia)
                    est["dias"] += 1
                    est["ultimo_dia"] = hoy.isoformat()
                    a.put("anticipo/estadistica", est)
        except Exception as ex:
            print(f"[cierre] anticipo: {ex}")

    # datos del agente Cripto (gratis): Bitcoin y dólar cripto
    if not simular:
        try:
            from .datos import gratis as _g
            a.put("cripto/datos", {"fecha": hoy.isoformat(), "btc": _g.yahoo("BTC-USD", "2y")[-300:],
                                   "dolar_cripto": dict(sorted(_g.dolar_cripto_historico().items())[-60:])})
        except Exception as ex:
            print(f"[cierre] cripto: {ex}")

    # huecos (p. ej. un cierre que falló): se completan pidiendo SOLO las fechas faltantes, máx. 10 por día
    if iol is not None:
        from datetime import date  # 21/12: timedelta ya viene de arriba (importarla acá la volvía local: "mae" fallaba)
        huecos = 0
        for tk in list(cache.indice):
            previas = [v["fecha"] for v in cache.velas(tk) if v["fecha"] < hoy.isoformat()]
            if not previas:
                continue
            ult = date.fromisoformat(previas[-1])
            faltan = [ult + timedelta(days=i) for i in range(1, (hoy - ult).days)
                      if es_dia_habil(ult + timedelta(days=i), a)]
            if faltan and huecos < 10 and consumo.puede_consultar(1):
                try:
                    cache.agregar(tk, iol.historial(tk, faltan[0], faltan[-1]), fuente="iol")
                    huecos += 1
                except Exception as e:
                    print(f"[hueco] {tk}: {e}")
    cache.guardar()

    reg = Registro(a)
    cambios = reg.actualizar_seguimiento(precios, hoy)
    try:  # foto del seguimiento de tu cartera: mañana se compara contra esto ("qué cambió hoy")
        sc = (a.get("ui/estado") or {}).get("seguimiento_cartera") or {}
        if sc:
            foto0 = a.get("cartera/foto") or {}
            previa = foto0 if foto0.get("fecha") and foto0["fecha"] < hoy.isoformat() else foto0.get("previa")
            a.put("cartera/foto", {"fecha": hoy.isoformat(), "tks": {tk: v.get("ahora") for tk, v in sc.items() if v.get("ahora")},
                                   "previa": {k: v for k, v in (previa or {}).items() if k != "previa"}})
    except Exception as ex:
        print(f"[cierre] foto cartera: {ex}")
    try:  # memoria por papel: cada idea cerrada deja su lección para el próximo debate de ese papel
        from .nucleo import protecciones as _prot
        a.put("memoria/papeles", _prot.memoria(reg.propuestas, (a.get("pronosticos/libreta") or [])[:600]))
    except Exception as ex:
        print(f"[cierre] memoria: {ex}")
    fechas = sorted({v["fecha"] for tk in cache.indice for v in cache.velas(tk)})[-40:]
    cierres = {tk: {v["fecha"]: v["cierre"] for v in cache.velas(tk)} for tk in cache.indice}
    reg.evaluar_senales(fechas, cierres)
    reg.guardar()
    try:  # 30/12 (Clau): el ranking mide también si le ganan al papel típico de su grupo
        reg.medir_contra_grupo(fechas, cierres, {tk: v[4] for tk, v in ((a.get("ui/panel") or {}).get("titulos") or {}).items() if len(v) > 4})
    except Exception as ex:
        print(f"[cierre] contra el grupo: {ex}")
    try:  # el ranking con la etiqueta de habilidad se refresca todos los días (los niveles se cierran los viernes)
        a.put("ranking/tabla", reg.ranking())
    except Exception as ex:
        print(f"[cierre] ranking: {ex}")
    rp = gratis.riesgo_pais() if not simular else {"valor": None}
    if rp.get("valor"):
        a.put("ref/riesgo_pais_cierre", {"valor": rp["valor"], "fecha": hoy.isoformat()})
    consumo.guardar()
    a.put("ui/cierre", {"fecha": hoy.isoformat(), "velas_agregadas": agregadas, "cambios": len(cambios),
                        "esperanza": reg.esperanza_mesa(), "consumo_iol": consumo.resumen()})
    nov_cg = []
    if not simular:
        try:  # 03/12 (Clau, CADO): las compras grandes revisadas se siguen solas; a la semana y al mes se dice si la mesa acertó
            from .agentes import seguimiento_compras as _sc
            lista_cg = _sc.cargar(a)
            nov_cg = _sc.actualizar(lista_cg, precios, hoy)
            a.put("papel/compras_grandes", lista_cg)
        except Exception as ex:
            print(f"[cierre] compras grandes: {ex}")
    try:  # 16/11: revisión diaria: avisa SOLO si pasó algo que valga la pena (si no, no escribe)
        from .agentes import revision_diaria as _rd
        _pts = _rd.armar(a, hoy, (a.get("ui/panel") or {}).get("titulos") or {}) + nov_cg
        print(f"[cierre] revisión del día: {len(_pts)} puntos" + (": " + " | ".join(_pts) if _pts else " (sin novedades, no se avisa)"))
        _rd.avisar(a, hoy, _pts)
    except Exception as ex:
        print(f"[cierre] revisión del día: {ex}")
    return {"corrio": True, "velas": agregadas, "cambios": len(cambios), "consumo": consumo.resumen()}


def calificadoras() -> dict:
    a = almacen_por_defecto()
    ia = IA()
    res = con_ia.calificadoras(ia, a, ahora().date())
    lic = con_ia.licitaciones(ia, a, ahora().date())
    from .datos.eventos import actualizar_licitaciones
    mae = actualizar_licitaciones(a, ahora().date(), ahora().strftime("%H:%M"), forzar=True)
    return {"cambios": len(res.get("cambios", [])), "licitacion": (lic.get("proxima") or {}).get("fecha"),
            "licitaciones_mae": len(mae.get("eventos") or [])}


def semanal() -> list[dict]:
    a = almacen_por_defecto()
    reg = Registro(a)
    reg.recalibrar()
    return reg.cerrar_ranking_semanal()


def _universo_cedears(a, paneles=None) -> list[str]:
    """CEDEARs que la mesa sigue: los que tienen historial + Mi lista + cartera (máx. 80)."""
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    ced = {tk for tk, x in panel.items() if x[4] == "cedears"}
    base = lambda t: t[:-1] if t[-1:] in ("D", "C") and t[:-1] in ced else t
    idx = set((a.get("cache/indice") or {}).keys())
    mios = {base(str(x.get("ticker", "")).upper()) for k in ("usuario/lista", "usuario/cartera") for x in (a.get(k) or [])}
    from .agentes.cripto import CEDEARS_CRIPTO
    from .agentes.panico import INDICES_CEDEAR
    return sorted(({base(t) for t in idx & ced} | (mios & ced) | (set(CEDEARS_CRIPTO + INDICES_CEDEAR) & ced)) - {""})[:95]


def _datos_ws(a, paneles, rango: str, ultimos: int | None = None) -> dict:
    from .datos import gratis
    d = gratis.datos_wallstreet(_universo_cedears(a, paneles), rango)
    if ultimos:
        d["indices"] = {k: v[-ultimos:] for k, v in d["indices"].items()}
        d["precios"] = {k: v[-ultimos:] for k, v in d["precios"].items()}
    return d


def entrenar() -> dict:
    """Entrenamiento con la historia: hace opinar a los agentes en cada día pasado y mide cuánto acertaron."""
    from .nucleo import calibracion
    a = almacen_por_defecto()
    cache = CacheHistorico(a)
    from .agentes import auditor as _aud_c; _aud_c.FUENTE_VELAS = cache.velas  # 15/12: colas en el auditor
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    grupos = {tk: x[4] for tk, x in panel.items()}
    series = {tk: cache.velas(tk) for tk in cache.indice}
    from .datos import gratis
    macro = gratis.series_macro()
    registro: list = []  # todas las opiniones de la historia, para que el Jefe aprenda combinaciones
    hist = calibracion.entrenar_con_historia(series, grupos, a.get("params/agentes") or {}, macro=macro, registro=registro)
    a.put("ranking/stats_historicas", hist)
    ens = {k: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom.)"
           for k, v in (hist.get("_ensenanza") or {}).items() if v.get("casos")}
    a.put("ranking/ensenanza", hist.get("_ensenanza") or {})
    # Estratega de Wall Street: 5 años en dólares
    from .agentes import wallstreet
    datos5 = _datos_ws(a, None, "5y")
    ws = wallstreet.entrenar(datos5, registro=registro)
    a.put("wallstreet/datos", {"fecha": datos5["fecha"], "indices": {k: v[-300:] for k, v in datos5["indices"].items()},
                               "precios": {k: v[-300:] for k, v in datos5["precios"].items()}})
    hist["wallstreet"] = ws["wallstreet"]
    a.put("ranking/stats_historicas", hist)
    a.put("ranking/ensenanza_ws", ws["ensenanza"])
    ens["wallstreet"] = {k: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom.)"
                         for k, v in ws["ensenanza"].items() if v.get("casos")}
    # Noche de Nueva York: ADRs contra acciones locales (lo realista: desde la apertura del día siguiente)
    from .agentes import adr
    adrs2 = {x: gratis.yahoo(x, "2y") for x in set(adr.ADRS.values())}
    hist["adr"] = adr.entrenar({loc: cache.velas(loc) for loc in adr.ADRS}, adrs2, macro.get("ccl") or {})
    a.put("ranking/stats_historicas", hist)
    ph = hist["adr"]["por_horizonte"]
    ens["adr"] = {k: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom.)"
                  for k, v in ph.items() if v.get("casos")}
    a.put("ranking/prueba_adr", ph)

    # Comprador de pánico: CEDEARs 5 años en dólares + acciones locales con el riesgo país
    from .agentes import panico
    acciones = {tk: cache.velas(tk) for tk in cache.indice if grupos.get(tk) == "acciones"}
    try:  # Cazador de ganadores: estrategias de Wall Street con 5 años de CEDEARs
        from concurrent.futures import ThreadPoolExecutor
        from .agentes import ganadores as _gan
        uni = _universo_cedears(a)
        with ThreadPoolExecutor(8) as ex:
            s5 = {tk: f for tk, f in zip(uni, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "5y"), uni)) if len(f) > 300}
        a.put("ganadores/prueba", _gan.entrenar(s5))
    except Exception as ex:
        print(f"[entrenar] ganadores: {ex}")
    try:  # herramientas profesionales (analistas, insiders, rotación sectorial) contra la historia
        from .agentes import profesionales as _pro
        from datetime import date as _d2
        rp = _pro.entrenar_todo(a, {tk: [[x["fecha"], x["c"]] for x in f] for tk, f in s5.items()}, ahora().date())
        for k, v in rp["herramientas"].items():
            print(f"[entrenar] profesionales {k}: activa={v['activa']} plazo={v['plazo']} {v['horizontes']}")
    except Exception as ex:
        print(f"[entrenar] profesionales: {ex}")
    try:  # el Ministro: reglas de política económica contra la historia
        from .agentes import ministro as _min
        from datetime import date as _d
        ser = _min.bajar_series(_d(2022, 1, 1), ahora().date())
        cier = {}
        for tk in set(_min.SOBERANOS + _min.BANCOS + _min.COBERTURA):
            if not cache.velas(tk):
                cache.asegurar_mae(tk)
            cier[tk] = {x["fecha"]: x["cierre"] for x in cache.velas(tk) if x.get("cierre")}
        a.put("ministro/prueba", _min.entrenar(ser, cier))
    except Exception as ex:
        print(f"[entrenar] ministro: {ex}")
    hist["panico"] = panico.entrenar(datos5["precios"], datos5["indices"], acciones, macro.get("riesgo_pais") or {}, registro=registro)
    a.put("ranking/stats_historicas", hist)
    a.put("ranking/prueba_panico", {"por_tipo": hist["panico"]["por_tipo"], "por_horizonte": hist["panico"]["por_horizonte"]})
    ens["panico"] = {k: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom. a 20 ruedas)"
                     for k, v in hist["panico"]["por_tipo"].items() if v.get("casos")}

    # Anticipador (días antes): precursores de subas de 5% en la semana, 5 años de CEDEARs + acciones locales
    from .agentes import anticipo as _ant
    ohlcv = {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        tks = list(datos5["precios"])
        for tk, f in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "5y"), tks)):
            if len(f) > 300:
                ohlcv[tk] = f
    for tk in cache.indice:
        if grupos.get(tk) == "acciones":
            vs = cache.velas(tk)
            if len(vs) > 120:
                ohlcv[tk] = [{"fecha": v["fecha"], "c": v["cierre"], "h": v.get("maximo") or v["cierre"],
                              "l": v.get("minimo") or v["cierre"], "v": v.get("volumen") or 0} for v in vs]
    sp = {f: c for f, c in datos5["indices"].get("SPY", [])}
    vx = {f: c for f, c in datos5["indices"].get("^VIX", [])}
    bt = {f: c for f, c in gratis.yahoo("BTC-USD", "5y")}
    mod_a = _ant.entrenar(ohlcv, sp, vx, bt)
    from .agentes import volatil as _V
    try:  # capacitación para tiempos volátiles (especialista + examen solo en días volátiles)
        dm_, um_ = _V.dias_mundo(sp, vx)
        mod_a["volatil"] = _V.capacitar(lambda **kw: _ant.entrenar(ohlcv, sp, vx, bt, **kw), dm_, um_, "Anticipador")
    except Exception as ex:
        print(f"[entrenar] volátil anticipador: {ex}")
    a.put("anticipo/modelo", mod_a)
    try:  # los otros dos anticipadores, con el mismo examen
        from .agentes import anticipadores as _A, profesionales as _pro3
        # 10 años gratis de Yahoo (.BA), en dólares CCL: con el efecto inflación sacado aprende mucho mejor (28/10)
        # cuántos años: los que ganaron la última comparación (10, 15 o 20; ver scripts/probar_arg20.py)
        import re as _re
        _v = _re.search(r"usd_(\d+)a", str((a.get("anticipo_arg/modelo") or {}).get("version", "")))
        anios_arg = int(_v.group(1)) if _v else 10
        acc_u, mv_u, rp10, ccl10 = _A.datos_arg([tk for tk, g in grupos.items() if g == "acciones"], anios_arg, a)
        ant_arg = a.get("anticipo_arg/modelo") or {}
        hm_arg = {"horizonte": ant_arg.get("horizonte") or 5, "meta": ant_arg.get("meta") or 5.0}
        m_arg = _A.entrenar_arg(acc_u, mv_u, rp10, ccl10, **hm_arg)
        m_arg["version"] = f"usd_{anios_arg}a"
        try:
            da_, ua_ = _V.dias_arg(mv_u, rp10)
            m_arg["volatil"] = _V.capacitar(lambda **kw: _A.entrenar_arg(acc_u, mv_u, rp10, ccl10, **hm_arg, **kw), da_, ua_, "Anticipador ARG")
        except Exception as ex:
            print(f"[entrenar] volátil ARG: {ex}")
        if m_arg.get("w"):
            a.put("anticipo_arg/modelo", m_arg)
        ced_e = {tk: f for tk, f in ohlcv.items() if grupos.get(tk) != "acciones"}
        try:  # 05/12: prueba histórica de las reglas de salida, cada viernes con los datos que ya bajó la capacitación
            from .agentes import reglas_historia as _RH
            _prev = a.get(_RH.CLAVE) or {}
            # 05/12 (Clau: la salida es tan clave como la entrada): todos los viernes, no una vez por mes
            if str(_prev.get("fecha") or "") <= (ahora().date() - timedelta(days=6)).isoformat():
                from .nucleo.config import config as _cfg_rh
                _rh = _RH.armar(acc_u, ced_e, ahora().date(), float(_cfg_rh()["capital"]["comision_ida_vuelta_pct"]))
                _rh["fuente"] = f"acciones argentinas {anios_arg} años (en dólares CCL), CEDEARs 5 años"
                a.put(_RH.CLAVE, _rh)
                print(f"[entrenar] reglas de salida: {len(_rh['conclusiones'])} conclusiones")
        except Exception as ex:
            print(f"[entrenar] reglas de salida: {ex}")
        try:  # 14/12: historia de pánicos y rebotes por rasgos (la línea de posiciones solo propone los grupos con ventaja)
            from .agentes import panico_historia as _PHi
            _prev_p = a.get(_PHi.CLAVE) or {}
            if str(_prev_p.get("fecha") or "") <= (ahora().date() - timedelta(days=27)).isoformat():
                _gp, _ = _PHi.armar(a, ahora().date())
                if len(_gp.get("casos") or []) > 500:
                    a.put(_PHi.CLAVE, _gp)
                print(f"[entrenar] historia de pánicos: {len(_gp.get('casos') or [])} casos")
        except Exception as ex:
            print(f"[entrenar] historia de pánicos: {ex}")
        g5 ={k: {f: c for f, c in gratis.yahoo(sym, "5y")} for k, sym in _A.GLOBALES.items()}
        e5 = {e: {f: c for f, c in gratis.yahoo(e, "5y")} for e in _pro3.NOMBRE_SECTOR}
        sect_e = {k: v for k, v in (a.get("profesionales/sectores") or {}).items() if v}
        m_mun = _A.entrenar_mundo(ced_e, sp, vx, bt, g5, sect_e, e5)
        try:
            m_mun["volatil"] = _V.capacitar(lambda **kw: _A.entrenar_mundo(ced_e, sp, vx, bt, g5, sect_e, e5, **kw), dm_, um_, "Anticipador Mundo")
        except Exception as ex:
            print(f"[entrenar] volátil mundo: {ex}")
        if m_mun.get("w"):
            a.put("anticipo_mundo/modelo", m_mun)
        ens["anticipador_arg"] = _A.resumen_prueba(m_arg)
        ens["anticipador_mundo"] = _A.resumen_prueba(m_mun)
    except Exception as ex:
        print(f"[entrenar] anticipadores arg/mundo: {ex}")
    ens["anticipador"] = {"motivo": mod_a.get("motivo"), "prueba": mod_a.get("prueba"), "activo": mod_a.get("activo")}

    # Cripto: BTC 5 años y dólar cripto desde 2023
    from .agentes import cripto
    from .datos import gratis as _g
    btc5 = _g.yahoo("BTC-USD", "5y")
    dcr = _g.dolar_cripto_historico()
    cr = cripto.entrenar(btc5, datos5["precios"], dcr, macro.get("ccl") or {}, registro=registro)
    # El Jefe aprende combinaciones (precio en dólares para CEDEARs, en pesos para acciones)
    from .nucleo import combinador
    precios_lbl = {tk: [c for _, c in s] for tk, s in datos5["precios"].items()}
    fechas_lbl = {tk: {f: i for i, (f, _) in enumerate(s)} for tk, s in datos5["precios"].items()}
    for tk in cache.indice:
        if tk not in precios_lbl and grupos.get(tk) == "acciones":
            vs = cache.velas(tk)
            precios_lbl[tk] = [v["cierre"] for v in vs]
            fechas_lbl[tk] = {v["fecha"]: i for i, v in enumerate(vs)}
    vix = datos5["indices"].get("^VIX")
    rp_m = macro.get("riesgo_pais") or {}
    datos_jefe = combinador.armar_datos(registro, precios_lbl, fechas_lbl, lambda f: combinador.contexto(f, btc5, vix, rp_m))
    modelo = combinador.entrenar(datos_jefe)
    a.put("jefe/modelo", modelo)
    ens["jefe"] = {"motivo": modelo.get("motivo"), "prueba": modelo.get("prueba"), "aprendio": modelo.get("lo_que_aprendio")}
    hist["cripto"] = cr["cripto"]
    a.put("ranking/stats_historicas", hist)
    a.put("ranking/ensenanza_cripto", cr["ensenanza"])
    a.put("cripto/datos", {"fecha": datos5["fecha"], "btc": btc5[-300:], "dolar_cripto": dict(sorted(dcr.items())[-60:])})
    ens["cripto"] = {k: v.get("veredicto") for k, v in cr["ensenanza"].items()}
    ens["cripto_por_plazo"] = {h: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom.)"
                               for h, v in cr["cripto"]["por_horizonte"].items() if v.get("casos")}
    ens["wallstreet_por_plazo"] = {h: f"{v['aciertos'] / v['casos'] * 100:.1f}% de {v['casos']} ({v['suma_ret'] / v['casos']:+.2f}% prom.)"
                                   for h, v in ws["wallstreet"]["por_horizonte"].items() if v.get("casos")}
    reg = Registro(a)
    cal = reg.recalibrar()
    a.put("ranking/tabla", reg.ranking())
    resumen = {ag: f"{c['acierto_pct']}% de {c['casos']} casos ({c['fuente']}) -> voto x{c['factor']}" for ag, c in cal.items()}
    try:  # 19/11: control semanal de la revisión en frío (¿alguna regla se volvió demasiado severa?)
        from .agentes import control_frio
        cf = control_frio.medir(a, ahora().date())
        ens["control_frio"] = cf.get("alertas") or "todas las reglas en orden"
    except Exception as ex:
        print(f"[entrenar] control frío: {ex}")
    try:  # 14/11: después de reentrenar, el informe de la semana (con lo que aprendieron los analistas) y aviso al celular
        informe_semana(a, cache, macro)
    except Exception as ex:
        print(f"[entrenar] informe: {ex}")
    return {"series": len(series), "calibracion": resumen, "ensenanza_economista": ens}


def informe_semana(a=None, cache=None, macro=None) -> dict:
    """Arma el informe de la semana, lo guarda (lo muestra la app) y avisa al celular."""
    import yaml as _y
    from .agentes import informe_semanal as _inf
    from .datos.eventos import flujos_bonos
    from .nucleo.config import RAIZ as _R, sector as _sector
    from .nucleo import push as _push
    a = a or almacen_por_defecto()
    cache = cache or CacheHistorico(a)
    macro = macro if macro is not None else gratis.series_macro(1)
    hoy = ahora().date()
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    aps = _y.safe_load((_R / "config" / "aprendizajes.yaml").read_text(encoding="utf-8")) or []
    try:  # 05/12: ¿acertaron los juicios de salida de cada día? (a 5 ruedas)
        from .agentes import reglas_historia as _rh
        a.put(_rh.CLAVE_EVAL, {"fecha": hoy.isoformat(), **_rh.evaluar(a.get(_rh.CLAVE_JUICIOS) or [], cache.velas)})
    except Exception as ex:
        print(f"[informe] juicios de salida: {ex}")
    try:  # 28/12: lo que anotó el sábado el Aprendiz (en sombra; rama sombra-aprendiz, público y sin datos tuyos)
        r_ap = gratis._S.get("https://raw.githubusercontent.com/clavdiod/mesa-de-dinero/sombra-aprendiz/informe.json", timeout=20)
        r_ap.raise_for_status()
        inf_ap = r_ap.json()
        viejo = (hoy - date.fromisoformat(str(inf_ap.get("actualizado"))[:10])).days > 9
        a.put("aprendiz/informe", None if viejo else inf_ap)
    except Exception as ex:
        print(f"[informe] aprendiz: {ex}")
    inf = _inf.armar(a, hoy, panel, cache.velas, _sector, flujos_bonos(a), macro, aps)
    a.put("informe/semanal", inf)
    al = a.get("ui/alertas") or []
    al = [x for x in al if not (x.get("tipo") == "informe" and x.get("fecha") == hoy.isoformat())]
    a.put("ui/alertas", ([{"fecha": hoy.isoformat(), "hora": ahora().strftime("%H:%M"), "ticker": "📰 Informe de la semana", "tipo": "informe",
                           "texto": inf["resumen"] + " Abrí la app para ver el informe completo y lo que aprendió la mesa."}] + al)[:60])
    _push.avisar(a, "📰 Informe de la semana", inf["resumen"], True)
    return inf


def mensual() -> dict:
    a = almacen_por_defecto()
    cache = CacheHistorico(a)
    from .agentes import auditor as _aud_c; _aud_c.FUENTE_VELAS = cache.velas  # 15/12: colas en el auditor
    series = [cache.velas(tk) for tk in cache.indice if len(cache.velas(tk)) >= 200]
    params = a.get("params/agentes") or {}
    pendientes = []
    for fn, ag in ((capacitacion.entrenar_tecnico, "tecnico"), (capacitacion.entrenar_historiador, "historiador")):
        r = fn(series, params.get(ag, {}))
        if r:
            pendientes.append({**r, "fecha": ahora().date().isoformat(), "estado": "pendiente"})
    a.put("capacitacion/pendientes", pendientes)
    return {"series": len(series), "propuestas_de_cambio": len(pendientes)}


def _extras_manana(a, cartera: list, estado: dict, lista: list, hoy) -> dict:
    """01/12 (pedido de Clau): analista de balances (último informe de resultados) y debate alcista/bajista de cada
    acción y CEDEAR que tenés o seguís; 02/12: lo que diría Buffett (solo CEDEARs: los datos salen de la SEC).
    Si algo falla, la revisión sale igual, sin esto."""
    from .agentes import balances, debate_cartera, exigido, fundamentos
    from .nucleo.ia import IA
    precios, seg = estado.get("precios") or {}, estado.get("seguimiento_cartera") or {}
    tk_ = lambda x: str((x.get("ticker") if isinstance(x, dict) else x) or "").upper()
    papeles = [(tk_(c), c) for c in cartera if tk_(c) and ((precios.get(tk_(c)) or {}).get("grupo") in ("acciones", "cedears") or tk_(c) in seg)]
    papeles += [(tk_(x), None) for x in lista if tk_(x)]
    if not papeles:
        return {}
    try:
        bal = balances.actualizar(a, [t for t, _ in papeles], hoy)
    except Exception as ex:
        print(f"[mañana] balances: {ex}")
        bal = {}
    # 02/12 (Clau: libros de Buffett): ventaja duradera, rendimiento para el dueño y valor de cada CEDEAR (SEC, semanal)
    buf = {}
    try:
        from .agentes import biblioteca
        ced = [t for t, _ in papeles if (precios.get(t) or {}).get("grupo") == "cedears"]
        bases = list(dict.fromkeys(t[:-1] if t[-1:] in ("D", "C") and len(t) > 3 else t for t in ced))
        if bases:
            biblioteca.actualizar(a, bases, hoy, maximo=12, solo=True)
        buf = {t: q for t in ced if (q := biblioteca.buffett_de(a, t))}
    except Exception as ex:
        print(f"[mañana] buffett: {ex}")
    fund, exi = {}, {}
    for t, _ in papeles:
        try:
            f_ = fundamentos.de(a, t)
            fund[t] = fundamentos.frase(f_)
            # 24/12: crecimiento exigido por el precio. Va a la vista de Clau y NO al debate: no es motivo de venta
            exi[t] = exigido.frase((f_ or {}).get("exigido"), f_, motivos=True)
        except Exception:
            pass
        if buf.get(t):
            fund[t] = (fund.get(t, "") + " " + biblioteca.frase_buffett(buf[t])).strip()
    try:
        deb = debate_cartera.armar(papeles, estado, bal, fund, IA())
    except Exception as ex:
        print(f"[mañana] debate: {ex}")
        deb = {}
    print(f"[mañana] balances {len(bal)}, debates {len(deb)} ({sum(1 for d in deb.values() if d.get('fuente') == 'ia')} con IA), buffett {len(buf)}")
    return {t: {"debate": deb.get(t), "balance": bal.get(t), "buffett": buf.get(t), "exigido": exi.get(t) or None} for t, _ in papeles}


def manana(simular: bool = False) -> dict:
    """01/12 (pedido de Clau): antes de que abra el mercado, qué conviene con cada papel que tenés. Un solo aviso por
    la app de la mesa. Devuelve solo cantidades (el log de GitHub es público: no se imprime la cartera)."""
    from .agentes import revision_manana
    from .datos.bymaeduca import flujos_guardados
    from .nucleo import push
    a = almacen_por_defecto()
    t = ahora()
    hoy = t.date()
    if not simular and not es_dia_habil(hoy, a):
        return {"corrio": False, "motivo": "día no hábil"}
    cartera, estado, lista = a.get("usuario/cartera") or [], a.get("ui/estado") or {}, a.get("usuario/lista") or []
    estado = {**estado, "reglas_historia": a.get("historia/reglas_salida"),  # 05/12: prueba histórica de las reglas
              "juicios_eval": a.get("historia/juicios_eval")}
    extras = _extras_manana(a, cartera, estado, lista, hoy)
    try:  # 15/12: el auditor usa las colas (valores extremos) también en la revisión de la mañana
        from .agentes import auditor as _aud_c
        _aud_c.FUENTE_VELAS = CacheHistorico(a).velas
    except Exception:
        pass
    inf = revision_manana.armar(cartera, estado, hoy, flujos_guardados(a), lista, extras, a.get("renta_fija/propuestas"))
    if not inf:
        return {"corrio": True, "papeles": 0}
    inf["hora"] = t.strftime("%H:%M")
    # 23/12: semáforo previo a la apertura (solo informa; en "sombra" se anota y no se muestra)
    from .agentes import semaforo
    inf = semaforo.correr(a, cartera, estado, t, inf, guardar=not simular)
    from .agentes import beta  # 26/12: cuánto dependen tus CEDEARs del S&P y su peor caída (solo informa; no va al aviso)
    inf = beta.agregar(inf, cartera, estado)
    from .agentes import riesgo_abierto  # 27/12: total si saltan todas las alarmas y si todo llega al objetivo (solo informa; no va al aviso)
    inf = riesgo_abierto.agregar(inf, cartera, estado)
    from .agentes import tope_anual  # 29/12: cuánto llevás en el año sobre toda tu plata y cuánto falta para tu tope (solo informa; no va al aviso)
    inf = tope_anual.agregar(a, inf, cartera, estado, hoy.isoformat(), guardar=not simular)
    if simular:
        from .agentes import auditor as _aud
        _aud._PENDIENTES.clear()
        return inf
    a.put("cartera/revision_manana", inf)
    try:  # 11/12: lo que frenó o marcó el auditor en la revisión de la mañana queda anotado
        from .agentes import auditor as _aud
        _aud.volcar(a, inf["hora"])
    except Exception as ex:
        print(f"[mañana] auditor: {ex}")
    try:  # 05/12: el juicio de salida de cada papel queda anotado para medir los viernes si acertó
        from .agentes import reglas_historia as _rh
        if inf.get("juicios"):
            a.put(_rh.CLAVE_JUICIOS, _rh.anotar(a.get(_rh.CLAVE_JUICIOS), inf["fecha"], inf["juicios"]))
    except Exception as ex:
        print(f"[mañana] juicios de salida: {ex}")
    al = [x for x in (a.get("ui/alertas") or []) if not (x.get("tipo") == "informe" and x.get("ticker") == inf["ticker"] and x.get("fecha") == inf["fecha"])]
    a.put("ui/alertas", ([{k: inf[k] for k in ("fecha", "hora", "ticker", "tipo", "texto", "lineas")}] + al)[:60])
    r = push.avisar(a, inf["ticker"], inf["corto"], importante=inf["urgente"])
    return {"corrio": True, "papeles": len(a.get("usuario/cartera") or []), "para_mirar": inf["atencion"], "enviadas": r.get("enviadas", 0)}


# 09/12: franja (hora ART, desde-hasta en minutos) en la que todavía sirve un respaldo de GitHub de cada tarea
FRANJA_RESPALDO = {"manana": (7 * 60, 10 * 60 + 45), "calificadoras": (9 * 60 + 30, 17 * 60),
                   "diario": (17 * 60, 23 * 60 + 59), "semanal": (17 * 60, 23 * 60 + 59), "entrenar": (17 * 60, 23 * 60 + 59)}


def respaldo_en_hora(tarea: str, dt) -> bool:
    fr = FRANJA_RESPALDO.get(tarea)
    if not fr:
        return True
    m = dt.hour * 60 + dt.minute
    return fr[0] <= m <= fr[1]


if __name__ == "__main__":
    tarea = sys.argv[1] if len(sys.argv) > 1 else "diario"
    fn = {"diario": diario, "calificadoras": calificadoras, "semanal": semanal, "mensual": mensual, "entrenar": entrenar,
          "informe": informe_semana, "manana": manana}[tarea]
    import os
    import traceback
    _a = almacen_por_defecto()
    _hoy = ahora().date().isoformat()
    _hechas = _a.get("tareas/hechas") or {}
    # 05/11: el respaldo de GitHub no corre en días sin mercado (no se consulta nada); semanal/entrenar no se repiten en la semana
    if os.environ.get("RESPALDO") and tarea != "mensual" and not es_dia_habil(ahora().date(), _a):
        print(f"::notice::{tarea}: día sin mercado, no se hace nada")
        sys.exit(0)
    if os.environ.get("RESPALDO") and tarea in ("semanal", "entrenar") and (_hechas.get(tarea) or "") >= (ahora().date() - timedelta(days=ahora().date().weekday())).isoformat():
        print(f"::notice::{tarea}: ya se hizo esta semana")
        sys.exit(0)
    # 09/12: el schedule de GitHub llega con horas de atraso (la de la mañana llegó 19:26; un cierre corrió a las 2 AM).
    # Un respaldo fuera de su franja ya no sirve: no corre.
    if os.environ.get("RESPALDO") and not respaldo_en_hora(tarea, ahora()):
        print(f"::notice::{tarea}: el respaldo llegó fuera de hora ({ahora():%H:%M}), no se hace nada")
        sys.exit(0)
    if os.environ.get("RESPALDO") and _hechas.get(tarea) == _hoy:
        print(f"::notice::{tarea}: ya se hizo hoy (respaldo sin trabajo)")
        sys.exit(0)
    import faulthandler
    # 21/12: el cierre se cortaba a los 20 min sin rastro; a los 17 se vuelca dónde está trabado
    faulthandler.dump_traceback_later(17 * 60, exit=False, file=sys.stderr)
    try:
        r = fn()
        _hechas[tarea] = _hoy
        _a.put("tareas/hechas", _hechas)
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        print(f"::notice::{tarea} OK: {str(r)[:1500]}")
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        print(f"::error::{tarea}: {type(e).__name__}: {str(e)[:400]} (en {tb.filename.split('/')[-1]}:{tb.lineno})")
        raise
