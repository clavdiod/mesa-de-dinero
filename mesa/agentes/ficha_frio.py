"""35. Ficha en frío: antes de comprar, lo que dicen los números de acá a un mes (y a un año), para decidir sin apuro.
Nace del 02/11 (YPFD): el análisis llegó después de la compra; tiene que estar antes.

- Rango normal a un mes (2 de cada 3 veces) según cómo se viene moviendo.
- Casos parecidos del MISMO papel en la historia guardada: misma distancia a su promedio de 20 ruedas (±3 puntos) y
  mismo movimiento de las últimas 20 ruedas (±6 puntos). Qué pasó 20 ruedas después.
- Chance de llegar al objetivo y de tocar el stop antes del plazo, en esos casos.
- El gráfico (cayendo / dejó de caer / alcista, mínimo anual) y los analistas en contra.
"""
from __future__ import annotations

import math
import statistics as st


# 19/11 (probado con 10 años, pedido de Clau): frenar una compra SOLO por estar 6% arriba de su promedio de 20 ruedas
# hacía perder oportunidades: esos casos rindieron +1,3% neto en CEDEARs (contra -0,2% de lo que pasaba) y -0,6% contra
# -1,3% en acciones argentinas. Queda como dato, no frena. Las demás reglas sí frenan peores casos y siguen.
# control_frio.py lo vuelve a medir cada viernes y avisa si alguna regla se vuelve demasiado severa o si conviene volver a prender esta.
# 19/11 (auditoría de todas las reglas): 'el gráfico sigue cayendo' tampoco frena más. Lo frenado solo por eso rindió
# +1,0% neto en CEDEARs (3.125 casos) y +0,1% en acciones argentinas (749), contra -0,2% y -0,9% de lo que pasaba.
# Una caída de verdad la siguen frenando el MACD negativo (acciones argentinas), la historia de casos parecidos y 'no paga'.
REGLAS_APAGADAS = {"E", "GC"}
# Coberturas: suben cuando el mercado cae o hay miedo. Se pueden proponer (es especular con cobertura), pero la ficha lo dice.
COBERTURAS = {"VXX", "UVXY", "VIXY", "SH", "PSQ", "SDS", "SQQQ", "SPXU", "DOG", "RWM"}


def _ema(x: list[float], n: int) -> list[float]:
    k, out = 2 / (n + 1), [x[0]]
    for v in x[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def lecturas(c: list[float], grupo: str | None) -> dict:
    """Tendencia, estructura correctiva, RSI y MACD, con lo que rindió cada lectura en 10 años (probado 02/11)."""
    # 01/01/2027 (Clau, rama claude/prueba-macd-semanal): en argentinas el MACD separa momentos del mercado, no papeles. Sigue frenando compras:
    # lo que frena solo él rindió -1,1% neto contra -0,6% de lo que pasa (4.741 y 3.629 casos); el rango de esa diferencia (-2,5 a +1,5) no alcanza para sacarlo.
    arg = grupo == "acciones"
    d = [b - a for a, b in zip(c[-200:], c[-199:])]
    au = _ema([max(x, 0) for x in d], 27)[-1]; ad = _ema([max(-x, 0) for x in d], 27)[-1]
    rsi = 100 - 100 / (1 + au / ad) if ad else 100
    m = [a - b for a, b in zip(_ema(c, 12), _ema(c, 26))]; sg = _ema(m, 9); h = [a - b for a, b in zip(m, sg)]
    m50, m200 = st.mean(c[-50:]), st.mean(c[-200:]) if len(c) >= 200 else st.mean(c)
    tend = "alcista" if c[-1] > m50 > m200 else "bajista" if c[-1] < m50 < m200 else "mixta"
    corr = c[-1] / max(c[-60:]) - 1
    correctiva = m50 > m200 and -0.20 <= corr <= -0.08
    out = {"rsi": round(rsi), "macd": "positivo" if h[-1] > 0 else "negativo", "macd_cruce": ("arriba" if h[-1] > 0 >= h[-2] else "abajo" if h[-1] < 0 <= h[-2] else None),
           "tendencia": tend, "correctiva": correctiva, "correccion_pct": round(corr * 100, 1)}
    t, buenas, malas = [], [], []
    t.append(f"Tendencia {tend} (precio contra sus promedios de 50 y 200 ruedas)")
    if correctiva:
        t.append(f"estructura correctiva: corrige {abs(corr) * 100:.0f}% dentro de una tendencia alcista")
    t.append(f"RSI {rsi:.0f}")
    t.append(f"MACD {out['macd']}" + (f" (cruzó hacia {out['macd_cruce']})" if out["macd_cruce"] else ""))
    if arg:  # acciones argentinas, 10 años, 20 ruedas
        if out["macd"] == "positivo":
            buenas.append("MACD positivo: en argentinas esos momentos rindieron +1,5% a un mes contra -1,0% con MACD negativo (habla del momento del mercado, no de este papel)")
        else:
            malas.append("MACD negativo: en argentinas esos momentos rindieron -1,0% a un mes contra +1,5% con MACD positivo (habla del momento del mercado, no de este papel)")
        if out["macd_cruce"] == "abajo":
            malas.append("el MACD acaba de cruzar hacia abajo (rindió -0,4% a un mes)")
        if rsi > 70:
            buenas.append("RSI arriba de 70: en acciones argentinas no es 'caro', rindió +2,6% (lo que sube sigue subiendo)")
        if correctiva and rsi < 40:
            buenas.append("corrección dentro de tendencia alcista con RSI bajo: rindió +7,4% promedio (pero solo 4 de cada 10 suben: pocas muy grandes)")
    else:  # CEDEARs
        if rsi < 30:
            buenas.append("RSI bajo 30 (sobrevendido): en CEDEARs rindió +2,0% a un mes contra +1,4% promedio")
        if rsi > 70:
            malas.append("RSI arriba de 70 (sobrecomprado): en CEDEARs rindió +1,0% contra +1,4% promedio")
        # 01/01/2027: que el MACD cruce hacia arriba ya no va "a favor" en CEDEARs: rindió igual que los demás el mismo día (-0,05; 30.389 casos)
    out.update(texto="; ".join(t), buenas=buenas, malas=malas)
    return out


PLAZO_LARGO = 63  # ruedas (3 meses) para medir las posiciones largas


def _caro_plazo(c: list[float], d_hoy: float, r_hoy: float, entrada: float, stop: float, obj: float | None, out: dict) -> str | None:
    """Posiciones de meses: ¿paga el riesgo medido a su plazo? Devuelve el motivo si no paga (None si paga)."""
    h = PLAZO_LARGO
    sube, baja = [], []
    for i in range(40, len(c) - h - 1):
        mm = st.mean(c[i - 19:i + 1])
        if abs(c[i] / mm - 1 - d_hoy) <= 0.03 and abs(c[i] / c[i - 20] - 1 - r_hoy) <= 0.06:
            fut = c[i + 1:i + h + 1]
            sube.append(max(fut) / c[i] - 1); baja.append(1 - min(fut) / c[i])
    riesgo = 1 - stop / entrada
    if len(sube) >= 8:
        tip, caida = st.median(sube), st.median(baja)
        en_juego = min(riesgo, caida)
        out["subida"] = {"tipica_pct": round(tip * 100, 1), "buena_pct": round(sorted(sube)[int(len(sube) * 0.75)] * 100, 1),
                         "riesgo_pct": round(riesgo * 100, 1), "caida_tipica_pct": round(caida * 100, 1), "plazo_ruedas": h}
        if tip < UMBRAL_PLAZO * en_juego:
            return (f"desde precios así suele subir {tip * 100:.1f}% en 3 meses y en el camino suele bajar {caida * 100:.1f}% "
                    f"(la alarma está a {riesgo * 100:.1f}%): no paga el riesgo").replace(".", ",")
    mx1 = max(c[-250:])
    if obj and mx1 / entrada - 1 < obj / entrada - 1:
        return (f"hasta su máximo del último año ({mx1:,.0f}) hay solo {(mx1 / entrada - 1) * 100:.1f}% y el objetivo pide "
                f"{(obj / entrada - 1) * 100:.1f}%: no hay lugar").replace(",", "X").replace(".", ",").replace("X", ".")
    return None


UMBRAL_PLAZO = 1.5
OBJ_FUERA_RANGO = "el objetivo queda fuera del rango normal de un mes"


def ficha(velas: list[dict], precio: float, plan: dict, estructura: dict | None, votos: list[dict], grupo: str | None = None,
          contexto: str | None = None, noticias: list[dict] | None = None, variacion: float | None = None,
          fundamentos: dict | None = None) -> dict | None:
    c = [v["cierre"] for v in velas if v.get("cierre")] + [float(precio)]
    if len(c) < 80:
        return None
    r = [math.log(b / a) for a, b in zip(c[-64:], c[-63:]) if a > 0 and b > 0]
    s = st.pstdev(r) * math.sqrt(20) if len(r) > 20 else None
    out = {"rango_1m": [round(precio * math.exp(-s), 2), round(precio * math.exp(s), 2)] if s else None}
    m20 = st.mean(c[-20:]); d_hoy = c[-1] / m20 - 1; r_hoy = c[-1] / c[-21] - 1
    obj, stop = plan.get("objetivo"), plan.get("stop")
    casos = []
    for i in range(40, len(c) - 21):
        mm = st.mean(c[i - 19:i + 1])
        if abs(c[i] / mm - 1 - d_hoy) <= 0.03 and abs(c[i] / c[i - 20] - 1 - r_hoy) <= 0.06:
            fut = c[i + 1:i + 21]
            llega = obj and any(x / c[i] >= obj / precio for x in fut)
            toca = stop and any(x / c[i] <= stop / precio for x in fut)
            casos.append((fut[-1] / c[i] - 1, llega, toca))
    malas = []
    # 02/11 (regla de Clau): ¿el precio de entrada es razonable? ¿cuánto suele subir desde acá?
    subidas = []
    for i in range(40, len(c) - 21):
        mm = st.mean(c[i - 19:i + 1])
        if abs(c[i] / mm - 1 - d_hoy) <= 0.03 and abs(c[i] / c[i - 20] - 1 - r_hoy) <= 0.06:
            subidas.append(max(c[i + 1:i + 21]) / c[i] - 1)
    entrada = float(plan.get("entrada") or precio)
    hi60, lo60 = max(c[-60:]), min(c[-60:])
    pos60 = (entrada - lo60) / (hi60 - lo60) if hi60 > lo60 else 0.5
    estirado = entrada / m20 - 1
    caro = []
    if estirado >= 0.06:
        if "E" in REGLAS_APAGADAS:  # 19/11: solo informativo (ver REGLAS_APAGADAS)
            out["estirada_pct"] = round(estirado * 100)
        else:
            caro.append(f"la entrada está {estirado * 100:.0f}% arriba de su promedio de 20 ruedas (estirada)".replace(".", ","))
    if pos60 >= 0.85:
        caro.append(f"la entrada está en el {pos60 * 100:.0f}% más alto de su rango de 3 meses")
    largo = int(plan.get("ruedas") or 0) >= 40 and grupo != "acciones"
    if largo and stop:
        # 18/12/2026 (Clau: "desde el 14-12 no hay propuestas de compra"): las posiciones de 3 a 12 meses llevan la alarma
        # a -25% a propósito (lejos del ruido). Medirlas a UN mes pedía +37,5% de suba típica en un mes y +50% hasta el
        # máximo del año: frenaba casi todo (21 de 25 papeles del 15 al 18/12). En CEDEARs se miden a su plazo (63 ruedas):
        # la suba típica de los casos parecidos contra la caída típica en el camino (o la alarma, si está más cerca), y el
        # lugar hasta el máximo del año contra el objetivo. Prueba con 10 años (scripts/probar_frio_posiciones.py, posición
        # de 3 meses con alarma -25% y objetivo +20%, 1,2% de comisiones):
        #   CEDEARs (59.072 casos, cualquier momento +1,18%): a un mes pasaban 1.705 (+5,2%); al plazo pasan 9.722 (+2,8%)
        #   y lo que frena rinde +0,86%. Lo que antes se frenaba y ahora pasa: 8.017 casos, +2,3% (más que cualquier momento).
        #   Acciones argentinas en dólares (39.647, cualquier momento -1,95%): a un mes pasan 3.383 (+1,4%); al plazo
        #   11.522 (+0,5%) y lo agregado solo +0,2%. Ahí la vara de un mes elige mejor: se queda como estaba.
        caro_largo = _caro_plazo(c, d_hoy, r_hoy, entrada, stop, plan.get("objetivo"), out)
        if caro_largo:
            caro.append(caro_largo)
    if len(subidas) >= 8 and stop and not largo:
        sub = sorted(subidas)
        tip, buena = sub[len(sub) // 2], sub[int(len(sub) * 0.75)]
        riesgo = 1 - stop / entrada
        out["subida"] = {"tipica_pct": round(tip * 100, 1), "buena_pct": round(buena * 100, 1), "riesgo_pct": round(riesgo * 100, 1)}
        if tip < 1.5 * riesgo:
            caro.append(f"desde precios así suele subir {tip * 100:.1f}% en un mes (1 de cada 4 veces, {buena * 100:.1f}%) y arriesgás {riesgo * 100:.1f}% hasta el stop: no paga el riesgo".replace(".", ","))
    # 02/11 (revisión de las compras de Clau): el techo real es el máximo del último año. Si hasta ahí no hay al menos
    # 2 veces lo que se arriesga hasta el stop, la entrada no paga. Y el objetivo nunca puede estar arriba de ese techo.
    mx1 = max(c[-250:])
    hasta_max = mx1 / entrada - 1
    out["max_1a"] = round(mx1, 2); out["hasta_max_pct"] = round(hasta_max * 100, 1)
    pct1 = sum(1 for x in c[-250:] if x < entrada) / len(c[-250:]) * 100
    out["percentil_1a"] = round(pct1)
    if stop and not largo and hasta_max < 2 * (1 - stop / entrada):
        caro.append(f"hasta su máximo del último año ({mx1:,.0f}) hay solo {hasta_max * 100:.1f}% y arriesgás {(1 - stop / entrada) * 100:.1f}%: no paga".replace(",", "X").replace(".", ",").replace("X", "."))
    # probado el 02/11 (10 años): en CEDEARs, cerca del máximo del año rinde menos (+0,9% contra +1,6% a 20 ruedas);
    # en acciones argentinas NO (+1,6% contra +1,2%: ahí el que sube sigue subiendo). La regla vale solo para CEDEARs.
    if pct1 >= 80 and grupo != "acciones":
        caro.append(f"la entrada está en el {100 - pct1:.0f}% más alto de los precios del último año")
    # pisos y techos del gráfico (con 2+ toques)
    try:
        from .grafico import _niveles, _pivotes
        w = c[-251:-1]
        hi_, lo_ = _pivotes(w)
        sop = [d for d in _niveles([w[j] for j in lo_], entrada, True) if d["toques"] >= 2 and d["nivel"] < entrada]
        res = [d for d in _niveles([w[j] for j in hi_], entrada, False) if d["toques"] >= 2 and d["nivel"] > entrada]
        if sop:
            s_ = max(sop, key=lambda d: d["nivel"]); out["piso"] = s_
            if grupo == "acciones" and entrada <= s_["nivel"] * 1.03:
                malas.append(f"está pegada a un piso ({s_['nivel']:,.0f}) y en acciones argentinas los pisos se perforan 7 de cada 10 veces: el stop tiene que ir debajo".replace(",", "."))
        if res:
            out["techo"] = min(res, key=lambda d: d["nivel"])
    except Exception:
        pass
    # volumen: en acciones argentinas, un día con el doble de volumen rindió +2,8% a 20 ruedas contra +0,5% (probado 02/11)
    vols = [x.get("volumen") or 0 for x in velas[-21:]]
    if len(vols) >= 21 and sum(vols[:-1]) > 0:
        rel = vols[-1] / (sum(vols[:-1]) / 20)
        out["volumen_rel"] = round(rel, 1)
    if obj and obj > mx1 * 1.02:
        out["objetivo_irreal"] = True
        malas.append(f"el objetivo ({obj:,.0f}) está arriba del máximo del último año ({mx1:,.0f})".replace(",", "."))
    try:
        lec = lecturas(c, grupo)
        out["lecturas"] = lec
        malas.extend(lec["malas"])
    except Exception:
        pass
    out["contexto"] = contexto
    if str(plan.get("ticker") or "").upper().rstrip("D") in COBERTURAS:  # 19/11: Clau: cubrirse está bien, pero que se sepa qué es
        out["cobertura"] = True
    if fundamentos and grupo == "cedears":  # 04/11: solo informativo, no suma ni resta al veredicto
        from .fundamentos import frase as _fr
        out["fundamentos"] = _fr(fundamentos) or None
        out["graham"] = fundamentos.get("graham") or None
        from .trampa import frase as _ftr  # 23/12: ¿la ganancia se puede sostener? Solo informa
        out["trampa"] = _ftr(fundamentos.get("trampa")) or None
        from .exigido import frase as _fex  # 24/12: ¿cuánto crecimiento ya está pagado en el precio? Solo informa
        out["exigido"] = _fex(fundamentos.get("exigido"), fundamentos) or None
    # noticias de la empresa (Corresponsal, Hechos del emisor, Calificadoras): explican movimientos raros de los indicadores
    nots = [n for n in noticias or [] if n.get("texto")]
    out["noticias"] = [{"dir": n.get("dir") or 0, "texto": str(n["texto"])[:220]} for n in nots[:3]]
    raro = abs(variacion or 0) >= 3 or (out.get("volumen_rel") or 0) >= 2
    if raro and nots:
        out["explica"] = str(max(nots, key=lambda n: abs(n.get("dir") or 0))["texto"])[:220]
    elif raro:
        out["explica"] = "se mueve fuerte sin una noticia de la empresa que lo explique: ojo, puede ser solo flujo de corto plazo"
    if any((n.get("dir") or 0) < 0 for n in nots) and not any((n.get("dir") or 0) > 0 for n in nots):
        malas.append("hay noticias de la empresa en contra")
    out["entrada_cara"] = caro
    # precio razonable: donde hasta el máximo del año hay al menos 2 veces el riesgo hasta el stop, y no estirado
    razon = min(m20 * 1.02, (mx1 + 2 * stop) / 3 if stop else m20)
    out["entrada_mejor"] = round(razon, 2) if caro and razon < entrada else None
    if len(casos) >= 8:
        v = sorted(x[0] for x in casos)
        out["historia"] = {"casos": len(casos), "mediana_pct": round(v[len(v) // 2] * 100, 1),
                           "arriba": round(sum(1 for x in v if x > 0) / len(v) * 100),
                           "llega_obj": round(sum(1 for x in casos if x[1]) / len(casos) * 100),
                           "toca_stop": round(sum(1 for x in casos if x[2]) / len(casos) * 100)}
    contra = [x["nombre"] for x in votos or [] if x.get("voto", 0) < 0 and x.get("cuenta", True)]
    out["contra"] = contra
    out["grafico"] = (estructura or {}).get("estado")
    # veredicto simple: ¿los números acompañan?
    h = out.get("historia") or {}
    if h and h["toca_stop"] > h["llega_obj"]:
        malas.append(f"en casos parecidos tocó el stop más veces ({h['toca_stop']}%) que el objetivo ({h['llega_obj']}%)")
    if h and h["mediana_pct"] < 0:
        malas.append(f"el caso típico terminó en {str(h['mediana_pct']).replace('.', ',')}% a un mes")
    if out["rango_1m"] and obj and obj > out["rango_1m"][1] * 1.05:
        malas.append(OBJ_FUERA_RANGO)
    if (estructura or {}).get("estado") == "cayendo":
        if "GC" in REGLAS_APAGADAS:
            out["cayendo_dato"] = True
        else:
            malas.append("el gráfico sigue cayendo")
    if len(contra) >= 2:
        malas.append(f"{len(contra)} analistas en contra")
    out["alertas"] = malas
    try:  # 15/12 (pedido de Clau): el Analista de Colas en cada evaluación. Solo informa, no cambia el veredicto.
        from . import colas as _colas
        from . import termometro_opciones as _to  # 17/12: con la IV de las opciones del papel, si las hay
        out["colas"] = _colas.para_ficha(c, float(precio), stop, obj, iv=_to.iv_de((plan or {}).get("ticker")))
    except Exception as ex_:
        print(f"[colas] {ex_}")
    out["veredicto"] = "cara" if caro else "acompañan" if not malas else "dudosos" if len(malas) == 1 else "en contra"
    return out


def motivo_corto(f: dict | None, entrada: float | None = None, precio: float | None = None) -> str:
    """24/11 (Clau: "para saber por qué no siguió aunque estaba seleccionada", "el precio actual también"): el motivo
    concreto en una línea, con el precio de ahora, la entrada del plan y el precio razonable."""
    def n(x):
        return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if x < 100 else f"{x:,.0f}".replace(",", ".")
    precios = []
    if precio:
        precios.append(f"precio actual {n(precio)}")
    if entrada and (not precio or abs(entrada / precio - 1) > 0.002):
        precios.append(f"entrada del plan {n(entrada)}")
    if not f:
        return "; ".join(precios + ["sin datos para revisar en frío"])
    v = f.get("veredicto")
    if v == "cara":
        mejor, base = f.get("entrada_mejor"), precio or entrada
        if mejor and base:
            pct = f"{(1 - mejor / base) * 100:.1f}".replace(".", ",")
            precios.append(f"precio razonable {n(mejor)} o menos ({pct}% más abajo)")
        return "entrada cara: " + "; ".join(precios + (f.get("entrada_cara") or [])[:1])
    if v in ("dudosos", "en contra"):
        return ("números flojos: " if v == "dudosos" else "números en contra: ") + "; ".join(precios + (f.get("alertas") or []))
    return "; ".join(precios + ["los números acompañan"])


def texto(f: dict | None) -> str:
    if not f:
        return ""
    n = lambda x: f"{x:,.0f}".replace(",", ".")
    p = []
    if f.get("rango_1m"):
        p.append(f"Rango normal a un mes: {n(f['rango_1m'][0])} a {n(f['rango_1m'][1])}.")
    h = f.get("historia")
    if h:
        p.append(f"En {h['casos']} momentos parecidos de este papel: terminó arriba {h['arriba']} de cada 100, caso típico {str(h['mediana_pct']).replace('.', ',')}% a un mes; "
                 f"llegó al objetivo {h['llega_obj']}%, tocó el stop {h['toca_stop']}%.")
    if f.get("subida"):
        u = f["subida"]
        p.append(f"Cuánto puede subir según la historia: lo típico {str(u['tipica_pct']).replace('.', ',')}% en un mes, y 1 de cada 4 veces {str(u['buena_pct']).replace('.', ',')}%; "
                 f"arriesgás {str(u['riesgo_pct']).replace('.', ',')}% hasta el stop.")
    if f.get("colas"):
        from .colas import texto_ficha
        p.append(texto_ficha(f["colas"]))
    if f.get("contexto"):
        p.append(f"Mercado: {f['contexto']}.")
    if f.get("noticias"):
        p.append("Noticias de la empresa: " + " · ".join(("🟢 " if n["dir"] > 0 else "🔴 " if n["dir"] < 0 else "⚪ ") + n["texto"] for n in f["noticias"][:2]))
    if f.get("explica"):
        p.append(f"Por qué se mueve hoy: {f['explica']}.")
    lec = f.get("lecturas")
    if lec:
        p.append(lec["texto"] + "." + (" A favor: " + "; ".join(lec["buenas"]) + "." if lec["buenas"] else ""))
    if f.get("max_1a"):
        p.append(f"Máximo del año {n(f['max_1a'])} ({str(f['hasta_max_pct']).replace('.', ',')}% arriba)" + (f"; próximo techo {n(f['techo']['nivel'])} ({f['techo']['toques']} toques)" if f.get("techo") else "")
                 + (f"; piso más cercano {n(f['piso']['nivel'])} ({f['piso']['toques']} toques)" if f.get("piso") else "") + ".")
    if f.get("fundamentos"):
        p.append(f["fundamentos"])
    if f.get("graham"):
        p.append(f["graham"])
    if f.get("trampa"):
        p.append(f["trampa"])
    if f.get("exigido"):
        p.append(f["exigido"])
    if (f.get("volumen_rel") or 0) >= 2:
        p.append(f"Hoy opera {str(f['volumen_rel']).replace('.', ',')} veces su volumen normal (en acciones argentinas eso rindió +2,8% a un mes contra +0,5%).")
    if f.get("cobertura"):
        p.append("🛡️ Es una cobertura: sube cuando el mercado cae o hay miedo, y con el tiempo pierde valor sola (sobre todo VXX). Sirve para unos días, no para quedársela.")
    if f.get("estirada_pct"):
        p.append(f"Está {f['estirada_pct']}% arriba de su promedio de 20 ruedas (dato: probado el 19/11, por sí solo no frena la compra).")
    if f.get("cayendo_dato"):
        p.append("El gráfico viene cayendo (dato: probado el 19/11, por sí solo no frena la compra).")
    if f.get("contra"):
        p.append("En contra: " + ", ".join(f["contra"]) + ".")
    p.append({"cara": "❌ Entrada cara: " + "; ".join(f.get("entrada_cara") or []) + (f". Precio razonable: {n(f['entrada_mejor'])} o menos." if f.get("entrada_mejor") else "."),
              "acompañan": "✅ Los números acompañan.", "dudosos": "⚠️ Ojo: " + "; ".join(f["alertas"]) + ".",
              "en contra": "❌ Los números no acompañan: " + "; ".join(f["alertas"]) + "."}[f["veredicto"]])
    return " ".join(p)
