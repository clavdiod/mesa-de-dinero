"""Posiciones de 1 a 12 meses (20/11, "probemos y vamos viendo"). Clau: "necesito que agarremos oportunidades".

Por qué existe: la simulación en papel de las operaciones de 2 semanas dio 600 cerradas con 12% ganadoras (los stops
quedaban dentro del ruido y saltaban antes de que la idea funcionara; auditado 20/11). Las ventajas que la historia sí
confirma son de meses, no de semanas. Esta línea propone solo esas, cada una con su prueba:

1. REBOTE EN DÓLARES (acciones argentinas, 3 meses). Cae 30%+ desde el máximo de 3 meses y 15%+ en el mes (en dólares
   CCL). 10 años, 64 acciones: mediana +4,4% (promedio +10,1%, suben 56%) contra -4,4% de cualquier día. Una alarma
   cercana (13%) saltaba antes del rebote 58% de las veces: el riesgo se maneja con el MONTO (que se banque -30%) y la
   alarma va lejos (debajo del mínimo del año o -25%).
2. GRAHAM (CEDEARs, 12 meses). Cumple 5+ de los 7 criterios del inversor defensivo y el precio está debajo de su valor
   según Graham (margen de seguridad). 576 balances 2010-2025: las de 5+ criterios le ganaron al S&P 60 de cada 100 años (+3,3%).

El riesgo se maneja con el tamaño: cantidad = riesgo por operación (1R de la configuración) / distancia a la alarma.
Cada propuesta dice de dónde puede salir la plata (lo que vence pronto en la cartera). Se mide sola en la simulación.
"""
from __future__ import annotations

import bisect
import re
from datetime import date, timedelta

CLAVE_CAND = "posiciones/candidatas"
MAX_DIA = 2
SPREAD_MAX = 1.5
MONTO_MIN = 20_000_000


def _usd(ccl_f: list[str], ccl: dict, f: str, p: float) -> float | None:
    i = bisect.bisect_right(ccl_f, f) - 1
    return p / ccl[ccl_f[i]] if i >= 0 else None


def rebotes(ctx, velas_de, ccl: dict, precio_de) -> list[dict]:
    """Acciones argentinas que hoy cumplen la regla del rebote en dólares."""
    fs = sorted(ccl)
    hoy = ctx.fecha.isoformat()
    out = []
    for tk, t in (ctx.por_simbolo or {}).items():
        if (t or {}).get("grupo") != "acciones":
            continue
        pr = precio_de(tk)
        v = velas_de(tk)
        if not pr or len(v) < 80:
            continue
        s = [u for u in (_usd(fs, ccl, x["fecha"], x["cierre"]) for x in v[-61:] if x.get("cierre")) if u]
        hoy_u = _usd(fs, ccl, hoy, pr)
        if len(s) < 40 or not hoy_u:
            continue
        s.append(hoy_u)
        dd, r20 = hoy_u / max(s[-60:]) - 1, hoy_u / s[-21] - 1
        if dd <= -0.30 and r20 <= -0.15:
            mn = min(x["minimo"] for x in v[-250:] if x.get("minimo"))
            out.append({"ticker": tk, "tipo": "rebote", "dd": round(dd * 100, 1), "r20": round(r20 * 100, 1), "min_1a": mn})
    return out


# 03/12 (BBAR -15% en 4 ruedas, comprada el 27/11 por un "rebote en dólares"): la línea de posiciones se salteaba
# controles que la mesa ya tenía. Tres frenos, solo para las acciones argentinas que se compran después de una caída:
# 1) Riesgo país arriba del tope: no bancos ni soberanos (la misma regla que el Comité; BBAR entró con 1.067).
# 2) La caída viene de un balance malo (titulares de resultados con márgenes o ganancias en baja): no es un rebote de
#    miedo, es el mercado poniéndole precio a menos ganancia. BBAR cayó 10% por el balance del 25/11 (ROE 4,9%).
# 3) La ficha en frío del propio papel dice que en momentos parecidos tocó el stop más que el objetivo Y el caso típico
#    terminó en baja (BBAR: 17 casos, -14,2% típico, stop 24% contra objetivo 12%). Se ignora la alerta de "objetivo fuera
#    del rango de un mes", que en una posición de 3 meses sale siempre.
_BALANCE = re.compile(r"\b(resultados?|balance|earnings|ganancias?|utilidad|trimestre|3T|Q[1-4])\b", re.I)
_BALANCE_MALO = re.compile(r"(ca[ií]das? de (sus )?m[aá]rgen|m[aá]rgen(es)? (se )?(achic|reduc|cae|ca[ií]|estrech|narrow)|decepcion|"
                           r"por debajo de lo esperado|\bmiss\b|earnings miss|ca[eí]da? (de )?(la |su )?(ganancia|utilidad)|"
                           r"(ganancia|utilidad) (cae|cay[oó]|se desplom|baj[aó])|p[eé]rdida (neta|trimestral)|recorte de (ganancia|dividendo))", re.I)
_TIPOS_CAIDA = ("rebote", "panico")


def frenos_caida(tipo: str, sec: str | None, grupo: str | None, rp: float | None, tope_rp: float | None,
                 ficha: dict | None, noticias_txt: str = "") -> list[str]:
    """Motivos para NO proponer una compra después de una caída (acción argentina). Vacío: se puede proponer."""
    if tipo not in _TIPOS_CAIDA or grupo != "acciones":
        return []
    out = []
    if rp and tope_rp and rp > tope_rp and sec in ("bancos", "soberanos"):
        out.append(f"riesgo país {rp:.0f} arriba de {tope_rp:.0f}: no se compran {sec}")
    elif tope_rp and not rp and sec in ("bancos", "soberanos"):  # 22/12: sin dato no se puede controlar el tope
        out.append(f"no hay dato de riesgo país para controlar el tope de {tope_rp:.0f}: no se compran {sec}")
    if noticias_txt and _BALANCE.search(noticias_txt) and _BALANCE_MALO.search(noticias_txt):
        out.append("la caída viene de un balance malo (no es miedo): esperar el próximo balance o que el precio se acomode")
    h = (ficha or {}).get("historia") or {}
    if h.get("casos", 0) >= 10 and (h.get("mediana_pct") or 0) < 0 and (h.get("toca_stop") or 0) > (h.get("llega_obj") or 0):
        out.append(f"en {h['casos']} momentos parecidos de este papel el caso típico terminó en {h['mediana_pct']:+.1f}% "
                   f"y tocó el stop ({h['toca_stop']}%) más que el objetivo ({h['llega_obj']}%)")
    return out


# 14/12/2026 (SPCE, Virgin Galactic): se propuso como pánico de Kostolany ("cayó 57% en un mes") y Clau compró 20 a
# $4.192,50; a las 3 horas iba -10%. No era miedo: el 12/11 la empresa atrasó por tercera vez sus vuelos (a 2027), quema
# ~US$90 millones por trimestre y abrió un programa para vender acciones por US$250 millones (más acciones = cada una vale
# menos). Prueba histórica (scripts/probar_panico_perdida.py, 289 CEDEARs, 10 años, lo publicado en la SEC hasta ese día):
#   gana plata:        882 casos · 3 meses +5,2% típico · suben 62 de 100 · tocó -25% antes que +20%: 16%
#   pierde plata:      291 casos · +1,5% (igual que cualquier momento, +1,2%) · suben 53 · tocó -25%: 27%
#   pierde y emite:     49 casos · -5,4% · suben 47 · peor 10% -48% · tocó -25%: 29%
# La ventaja del pánico es de empresas que ganan plata: en las que pierden, la caída suele ser el precio de lo que viene.
def frenos_perdida(tipo: str, grupo: str | None, fund: dict | None) -> list[str]:
    """Motivo para NO proponer un pánico de CEDEAR en una empresa que da pérdida. Sin fundamentos no frena."""
    if tipo != "panico" or grupo != "cedears" or not fund or fund.get("eps_12m") is None:
        return []
    if fund["eps_12m"] < 0:
        return [f"la empresa da pérdida (ganancia por acción de 12 meses {str(round(fund['eps_12m'], 2)).replace('.', ',')} dólares): "
                "en 10 años, el pánico en empresas que pierden plata no tuvo ventaja (+1,5% típico a 3 meses, tocó la alarma "
                "27 de cada 100 veces contra 16 en las que ganan)"]
    return []


# 11/12/2026 (YPFD y SLV): la línea de posiciones proponía compras que la propia mesa rechazaba el mismo día. YPFD salió
# a las 11:20 con su ficha diciendo "❌ Entrada cara: no paga el riesgo" y el debate de las 11:00 en "Evitar: 0 a favor,
# 3 en contra". La ficha se mostraba como "mirada de semanas, no frena" y el debate no se consultaba. Clau decide con el
# análisis diario de todos los analistas: estos dos frenos valen para TODA posición (rebote, pánico, Graham, Lynch...).
def frenos_mesa(ficha: dict | None, debate: dict | None, hoy_s: str) -> list[str]:
    """Motivos para NO proponer porque la propia mesa dice que no. Vacío: se puede proponer."""
    out = []
    sup = ((debate or {}).get("supervisor") or {}) if (debate or {}).get("fecha") == hoy_s else {}
    if sup.get("veredicto") == "evitar":
        det = (sup.get("detalle") or [""])[0]
        out.append(f"el debate de hoy dice {str(sup.get('titulo') or 'evitar').lower()}" + (f" ({det.split(' (')[0]})" if det else ""))
    if (ficha or {}).get("veredicto") == "cara":
        out.append("la ficha en frío dice entrada cara: " + "; ".join((ficha.get("entrada_cara") or [])[:1]))
    return out


# 11/12/2026 (Clau: "qué pasó con estas pérdidas"): entre el 30/11 y el 04/12 la línea de posiciones propuso 6 pánicos de
# Kostolany en CEDEARs y 4 eran la misma apuesta (NVDA, TSM, NBIS, MRVL: chips/IA) más bitcoin (IBIT). El +6,8% típico de la
# historia es por papel suelto; cinco papeles que se mueven juntos son UNA apuesta: cuando el tema siguió cayendo, cayeron
# todos. Además los CEDEARs caían en sector "otros", así que el tope de 2 por sector del Comité no los veía.
TEMAS = {
    "chips_ia": {"NVDA", "TSM", "MRVL", "NBIS", "AMD", "AVGO", "MU", "ASML", "INTC", "QCOM", "ARM", "SMCI", "CRWV", "LRCX",
                 "AMAT", "KLAC", "IREN", "TXN", "ADI", "ON", "MCHP", "SNPS", "CDNS", "PLTR", "ORCL", "ANET", "VRT", "DELL",
                 # 11/12: memorias y almacenamiento para centros de datos (SNDK caía en "sin tema" y el tope no la veía)
                 "SNDK", "WDC", "STX", "SMH", "SOXX", "CRDO", "ALAB", "COHR"},
    "cripto": {"IBIT", "ETHA", "FBTC", "GBTC", "BITO", "MSTR", "COIN", "RIOT", "MARA", "HUT", "BITF", "CLSK", "HOOD"},
    "energia": {"VIST", "YPF", "YPFD", "PAMP", "TGSU2", "TGS", "PBR", "XOM", "CVX", "OXY", "SLB", "BP", "SHEL"},
    "metales": {"SLV", "GLD", "GDX", "NEM", "GOLD", "HL", "PAAS", "AG", "COPX", "FCX", "SCCO", "VALE", "RIO"},
}
MAX_POR_TEMA = 2


def tema(tk: str) -> str | None:
    """Grupo de papeles que se mueven juntos. None si no se sabe (no frena)."""
    t = (tk or "").upper()
    for nombre, tks in TEMAS.items():
        if t in tks or (t.endswith(("D", "C")) and t[:-1] in tks):
            return nombre
    try:
        from ..nucleo.config import sector
        s = sector(t)
    except Exception:
        return None
    return None if s in (None, "otros") else s


def frenos_concentracion(tk: str, tickers_tomados: list[str], max_n: int = MAX_POR_TEMA) -> list[str]:
    """Motivo para NO proponer si ya hay max_n papeles del mismo tema entre la cartera y las posiciones de estos días."""
    tm = tema(tk)
    if not tm:
        return []
    mismos = sorted({x.upper() for x in tickers_tomados if x and x.upper() != tk.upper() and tema(x) == tm})
    if len(mismos) >= max_n:
        return [f"ya hay {len(mismos)} papeles del mismo tema ({tm.replace('_', '/')}: {', '.join(mismos[:5])}): "
                "se mueven juntos, otro más es la misma apuesta"]
    return []


CLAVE_KOST = "posiciones/kostolany"
# ETFs apalancados: pierden valor solos con la volatilidad; no son para posiciones de meses (20/11)
APALANCADOS = {"TQQQ", "SQQQ", "SPXL", "SPXU", "UPRO", "SOXL", "SOXS", "TNA", "TZA", "LABU", "FAS", "TECL", "NUGT", "UVXY", "SDS", "SSO", "QLD"}


def preparar_kostolany(almacen, cache, hoy: date) -> dict:
    """En el cierre (20/11, Kostolany probado): la fase de PÁNICO del huevo = cae 10%+ en 20 ruedas con volumen 1,5 veces
    o más el normal. A 3 meses: CEDEARs +6,8% típico (suben 64 de cada 100) contra +1,2% de cualquier momento; acciones
    argentinas en dólares +3,9% (55 de cada 100) contra -4,2%. CEDEARs: precio y volumen de EE.UU. (Yahoo);
    acciones argentinas: las velas de la mesa en dólares CCL."""
    from concurrent.futures import ThreadPoolExecutor
    from ..datos import gratis
    pan = (almacen.get("ui/panel") or {}).get("titulos") or {}

    def fase(c, v):
        if len(c) < 61 or not v or sum(v[-60:-20]) <= 0:
            return None
        vr = (sum(v[-20:]) / 20) / (sum(v[-60:-20]) / 40)
        r = c[-1] / c[-21] - 1
        if r < -0.60 or vr > 10:  # más que eso suele ser un cambio de ratio, un agrupamiento o un dato roto (EMBJ, SDA 20/11)
            return None
        return {"r20": round(r * 100, 1), "vol": round(vr, 1)} if r <= -0.10 and vr >= 1.5 else None
    from .ficha_frio import COBERTURAS
    no_va = COBERTURAS | APALANCADOS
    out = []
    ced = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C")) and t not in no_va]
    with ThreadPoolExecutor(8) as ex:
        for t, v in zip(ced, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "6mo"), ced)):
            f = fase([x["c"] for x in v], [x.get("v") or 0 for x in v]) if v else None
            if f:
                out.append({"ticker": t, "tipo": "panico", "mercado": "cedears", **f})
    try:
        ccl = gratis.ccl_historico(); fs = sorted(ccl)
        for t, x in pan.items():
            if not x or len(x) < 5 or x[4] != "acciones":
                continue
            v = cache.velas(t)[-61:]
            c = [u for u in (_usd(fs, ccl, y["fecha"], y["cierre"]) for y in v if y.get("cierre")) if u]
            f = fase(c, [y.get("volumen") or 0 for y in v]) if len(c) == len(v) else None
            if f:
                out.append({"ticker": t, "tipo": "panico", "mercado": "acciones", **f})
    except Exception as ex_:
        print(f"[kostolany] acciones: {ex_}")
    res = {"fecha": hoy.isoformat(), "lista": out}
    almacen.put(CLAVE_KOST, res)
    print(f"[kostolany] fase de pánico: {len(out)} papeles")
    return res


def retrocesos(ctx, velas_de, ccl: dict, precio_de) -> list[dict]:
    """20/11 (Murphy, probado): acción argentina en tendencia alcista (en dólares, arriba de su promedio de 200 ruedas) cuyo
    RSI acaba de bajar de 30: a 3 meses +3,9% típico (suben 55 de cada 100) contra -5,5% de cualquier momento (179 casos)."""
    import numpy as np
    fs = sorted(ccl)
    out = []
    for tk, t in (ctx.por_simbolo or {}).items():
        if (t or {}).get("grupo") != "acciones":
            continue
        pr = precio_de(tk)
        v = velas_de(tk)
        if not pr or len(v) < 230:
            continue
        s = [u for u in (_usd(fs, ccl, x["fecha"], x["cierre"]) for x in v[-260:] if x.get("cierre")) if u]
        hoy_u = _usd(fs, ccl, ctx.fecha.isoformat(), pr)
        if len(s) < 220 or not hoy_u:
            continue
        c = np.array(s + [hoy_u])
        d = np.diff(c)
        def _ema(x, n):
            k, o = 2 / (n + 1), [x[0]]
            for y in x[1:]:
                o.append(y * k + o[-1] * (1 - k))
            return np.array(o)
        up, dn = _ema(np.maximum(d, 0), 27), _ema(np.maximum(-d, 0), 27)
        r = 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))
        if c[-1] > c[-200:].mean() and r[-1] < 30 and r[-2] >= 30:
            out.append({"ticker": tk, "tipo": "retroceso", "rsi": round(float(r[-1])), "sobre200": round((c[-1] / c[-200:].mean() - 1) * 100, 1)})
    return out


def graham(almacen) -> list[dict]:
    t = almacen.get("biblioteca/graham") or {}
    out = []
    for tk, x in t.items():
        ev = x.get("ev") or {}
        if ev.get("cumple", 0) >= 5 and (ev.get("margen_pct") or -1) >= 0:
            out.append({"ticker": tk, "tipo": "graham", "cumple": ev["cumple"], "margen": ev["margen_pct"], "frase": x.get("frase")})
    out = sorted(out, key=lambda c: (-c["cumple"], -c["margen"]))
    # 20/11 (Lynch, probado a 12 meses): caja neta de más de 10% del precio (+15% contra el S&P, sin bancos ni financieras) o crece + PEG<1 + poca deuda (+4,2%)
    from .biblioteca import es_combo_lynch
    ya_ = {c["ticker"] for c in out}
    for tk, x in t.items():
        ly = x.get("lynch") or {}
        if tk in ya_ or not ly or ly.get("categoria") == "ciclica" or (ly.get("deuda_patrimonio") or 0) > 1:
            continue
        from .biblioteca import es_formula_magica
        if es_formula_magica(x.get("calidad")) and not ((ly.get("caja_neta_pct") or 0) > 10 or es_combo_lynch(ly)):
            q_ = x["calidad"]
            out.append({"ticker": tk, "tipo": "greenblatt", "ey": q_["ey"], "roc": q_["roc"], "frase": x.get("frase_calidad")})
            continue
        if (ly.get("caja_neta_pct") or 0) > 10 or es_combo_lynch(ly):
            out.append({"ticker": tk, "tipo": "lynch", "caja": ly.get("caja_neta_pct"), "peg": ly.get("peg"), "categoria": ly.get("categoria"),
                        "frase": x.get("frase_lynch")})
    return out


def fondeo(almacen, cartera: list[dict], hoy: date) -> str:
    """De dónde puede salir la plata: lo que vence pronto en la cartera (Clau: "no tengo disponible")."""
    try:
        from ..datos.bymaeduca import flujos_guardados
        fl = flujos_guardados(almacen)
        lim = (hoy + timedelta(days=35)).isoformat()
        vence = sorted((str((fl.get(c["ticker"]) or {}).get("vence") or ""), c["ticker"]) for c in cartera)
        pr = [f"{tk} vence el {f[8:10]}/{f[5:7]}" for f, tk in vence if hoy.isoformat() < f <= lim]
        return ("Para la plata: " + "; ".join(pr) + ".") if pr else ""
    except Exception:
        return ""


INICIO, FIN = "11:10", "16:55"


def proponer(ctx, almacen, hoy: date, cartera: list[dict], previas: list[dict], un_r: float, hora: str, max_monto: float | None = None,
             noticias_de=None, vetos: set | None = None) -> list[dict]:
    """Hasta 2 por día, en cualquier momento de la rueda (lista de candidatas rearmada cada hora)."""
    import hashlib
    from ..nucleo.calc import spread_pct
    from ..nucleo.config import sector
    from ..nucleo.faltantes import riesgo_pais_tope
    # 18/12 (Clau: "no importa en qué horario, si hay algo atractivo mandalo a la hora que sea"): toda la rueda (antes 11:20
    # a 16:30). Los primeros minutos los cubre el control de diferencia entre puntas (SPREAD_MAX).
    if not (INICIO <= (hora or "") < FIN) or not un_r:
        return []
    hoy_s = hoy.isoformat()
    ya = {p["ticker"] for p in previas if p.get("linea") == "posicion" and p.get("fecha", "") >= (hoy - timedelta(days=20)).isoformat()}
    try:  # 20/11 (Marks): con calma en Argentina, más prudencia (1 por día); con miedo o neutral, hasta 2
        from .ciclo import max_posiciones_dia
        max_dia = max_posiciones_dia(almacen, MAX_DIA)
    except Exception:
        max_dia = MAX_DIA
    if sum(1 for p in previas if p.get("linea") == "posicion" and p.get("fecha") == hoy_s) >= max_dia:
        return []
    cand = almacen.get(CLAVE_CAND) or {}
    # 18/12: la lista se rearma cada hora (antes una vez al día): un pánico o un rebote de la tarde también entra
    if cand.get("fecha") != hoy_s or str(cand.get("hora") or "")[:2] != (hora or "")[:2]:
        from ..datos import gratis
        ccl = gratis.ccl_historico()
        precio_de = lambda tk: ((ctx.titulo(tk) or {}).get("ultimo"))
        kost = [k for k in ((almacen.get(CLAVE_KOST) or {}).get("lista") or []) if (almacen.get(CLAVE_KOST) or {}).get("fecha", "") >= (hoy - timedelta(days=4)).isoformat()]
        reb = rebotes(ctx, ctx.cache.velas, ccl, precio_de)
        reb += [x for x in retrocesos(ctx, ctx.cache.velas, ccl, precio_de) if x["ticker"] not in {r["ticker"] for r in reb}]
        en_reb = {r["ticker"] for r in reb}
        cand = {"fecha": hoy_s, "hora": hora, "lista": reb + [k for k in kost if k["ticker"] not in en_reb] + graham(almacen)[:8]}
        almacen.put(CLAVE_CAND, cand)
    mias = {c["ticker"] for c in cartera}
    out = []
    try:
        debates = almacen.get("ui/debates") or {}
    except Exception:
        debates = {}
    # cuando cae todo el mercado salen muchas: primero las más operadas (entrar y salir sin mover el precio)
    orden = {"rebote": 0, "retroceso": 0, "panico": 1}
    lista = sorted(cand.get("lista") or [], key=lambda c: (orden.get(c["tipo"], 2), -((ctx.titulo(c["ticker"]) or {}).get("monto") or 0)))
    for c in lista:
        if len(out) + sum(1 for p in previas if p.get("linea") == "posicion" and p.get("fecha") == hoy_s) >= max_dia:
            break
        tk = c["ticker"]
        t = ctx.titulo(tk) or {}
        pr = t.get("ultimo")
        if tk in ya or not pr:
            continue
        if vetos and tk in vetos:
            continue  # hecho grave del emisor (CNV): no se compra
        sp = spread_pct(t, hora)
        if (sp is not None and sp > SPREAD_MAX) or ((t.get("monto") or 0) < MONTO_MIN and t.get("grupo") == "acciones"):
            continue  # 19/11 (GCLA): con mucha diferencia entre puntas o poco volumen, la ventaja se la come la entrada
        entrada = float(t.get("venta") or pr) if sp is not None else float(pr)
        if c["tipo"] == "rebote":
            # alarma lejos: debajo del mínimo del año si eso queda entre -12% y -25%; si no (ya está en el mínimo o muy
            # arriba), -25%. Nunca pegada: el 58% de las veces una alarma al 13% saltaba antes del rebote (20/11).
            m_ = c["min_1a"] * 0.98
            stop = round(m_ if entrada * 0.75 <= m_ <= entrada * 0.88 else entrada * 0.75, 2)
            meses, objetivo = 3, round(entrada * 1.25, 2)
            por_que = (f"📅 Posición de 3 meses (rebote en dólares): cayó {abs(c['dd']):.0f}% en dólares desde su máximo de 3 meses y "
                       f"{abs(c['r20']):.0f}% en el último mes. En 10 años, con 64 acciones argentinas, después de caídas así rindió a 3 meses "
                       f"+4,4% típico (+10% promedio) y subió 56 de cada 100 veces, contra -4,4% de un día cualquiera. Puede seguir cayendo "
                       f"antes de rebotar: por eso la alarma va lejos y el monto es chico.")
        elif c["tipo"] == "retroceso":
            stop = round(entrada * 0.75, 2)
            meses, objetivo = 3, round(entrada * 1.20, 2)
            por_que = (f"📅 Posición de 3 meses (retroceso en tendencia alcista, Murphy): en dólares está {str(c['sobre200']).replace('.', ',')}% arriba de su "
                       f"promedio de 200 ruedas y el RSI acaba de bajar a {c['rsi']}. En 10 años, con acciones argentinas, esa caída dentro de una suba "
                       "rindió a 3 meses +3,9% típico (subieron 55 de cada 100), contra -5,5% de cualquier momento. Son 179 casos: muestra chica.")
        elif c["tipo"] == "panico":
            stop = round(entrada * 0.75, 2)
            meses, objetivo = 3, round(entrada * 1.20, 2)
            # 14/12: ya no se cita el promedio de todos los pánicos (+6,8%): mezclaba casos muy distintos. Lo que dice la
            # historia de los casos PARECIDOS a este se agrega abajo (panico_historia), y sin esa prueba no se propone.
            por_que = (f"📅 Posición de 3 meses (pánico de Kostolany): cayó {abs(c['r20']):.0f}% en un mes con {str(c['vol']).replace('.', ',')} veces "
                       "su volumen normal: los que tiemblan están vendiendo. Puede seguir cayendo antes de rebotar: alarma lejos y monto chico.")
        elif c["tipo"] == "greenblatt":
            stop = round(entrada * 0.75, 2)
            meses, objetivo = 12, round(entrada * 1.30, 2)
            por_que = (f"📅 Posición de 12 meses (fórmula mágica de Greenblatt): rinde {str(c['ey']).replace('.', ',')}% sobre lo que vale toda la empresa "
                       f"y gana {c['roc']}% sobre el capital que usa: buen negocio a buen precio. En 2009-2025 las que la cumplían le ganaron al S&P 500 "
                       "56 de cada 100 años (+3,4%). Greenblatt avisa: puede fallar años enteros; es para tener paciencia.")
        elif c["tipo"] == "lynch":
            stop = round(entrada * 0.75, 2)
            meses, objetivo = 12, round(entrada * 1.30, 2)
            por_que = ("📅 Posición de 12 meses (Lynch): "
                       + (f"tiene caja neta por {str(c['caja']).replace('.', ',')}% de su precio: en 2009-2025 las empresas así le ganaron al S&P 500 69 de cada 100 años (+15%). "
                          if (c.get("caja") or 0) > 10 else
                          f"crece, está barata para lo que crece (PEG {str(c['peg']).replace('.', ',')}) y debe poco: en 2009-2025 le ganaron al S&P 500 56 de cada 100 años (+4,2%). "))
        else:
            stop = round(entrada * 0.75, 2)
            meses, objetivo = 12, round(entrada * 1.30, 2)
            por_que = (f"📅 Posición de 12 meses (Graham): cumple {c['cumple']} de 7 criterios del inversor defensivo y el precio está "
                       f"{c['margen']}% debajo de lo que valdría según su fórmula (margen de seguridad). En 2010-2025, las que cumplían 5 o más "
                       f"le ganaron al S&P 500 60 de cada 100 años (+3,3%).")
        try:  # 20/11 (Clau): qué tiempo aprox hace falta tenerla para ganar (scripts/probar_plazos.py)
            from .cartera_hoy import PLAZOS
            pz = (PLAZOS["rebote"] if c["tipo"] in ("rebote", "retroceso") else
                  PLAZOS["panico_ced" if c.get("mercado") == "cedears" else "panico_acc"] if c["tipo"] == "panico" else
                  "pensada para un año: la ventaja de estas reglas se midió a 12 meses")
            por_que += f" ⏳ Tiempo: {pz}."
        except Exception:
            pass
        if c["tipo"] == "rebote" and tk in mias:
            por_que += " Ya tenés este papel: esto sería sumar."
        # 20/11 (Clau: "las noticias afectan y sirven para tomar decisiones, siempre analizar todo"): noticias de la empresa,
        # ficha en frío y lo que dicen los libros, en TODA posición. Noticias solo en contra y fuertes: no se propone.
        nots, sen_n = [], None
        if noticias_de:
            try:
                sen_n = next(iter(noticias_de([tk])), None)
            except Exception as ex_n:
                print(f"[posiciones] noticias {tk}: {ex_n}")
        if sen_n is not None:
            nots = [{"dir": sen_n.direccion, "texto": sen_n.texto}]
            if sen_n.direccion < 0 and sen_n.fuerza >= 0.4:
                print(f"[posiciones] {tk}: noticias fuertes en contra, no se propone: {sen_n.texto[:120]}")
                continue
        riesgo_u = entrada - stop
        cant = int(un_r / riesgo_u) if riesgo_u > 0 else None
        # 20/11 (Marks, Lo más importante): las más movedizas no rinden más, solo duelen más (CEDEARs 10 años: peor caída
        # típica en un año -44% contra -17% de las tranquilas; pierden 30%+ en el año 22 de cada 100 contra 2). Mitad de monto.
        try:
            import numpy as _np
            cs_ = [x["cierre"] for x in ctx.cache.velas(tk)[-251:] if x.get("cierre")]
            vol = float(_np.std(_np.diff(_np.log(cs_))) * _np.sqrt(250)) if len(cs_) > 120 else None
        except Exception:
            vol = None
        if vol and vol > 0.60 and cant:
            cant = max(1, cant // 2)
            por_que += (f" Ojo: se mueve mucho ({vol * 100:.0f}% anual). Según Marks y la historia, las más movedizas no rinden más,"
                        " solo duelen más: la cantidad sugerida va a la mitad.")
        if cant and max_monto and cant * entrada > max_monto:
            cant = int(max_monto / entrada)  # tope por posición (usuario/capital tope_posicion_pct; 25% desde el 20/11)
        f_ = fondeo(almacen, cartera, hoy)
        ficha, ficha_txt = None, ""
        try:
            from . import ficha_frio, estructura
            from .fundamentos import de as _fde
            vel_ = ctx.cache.velas(tk)
            pl_ = {"ticker": tk, "entrada": entrada, "stop": stop, "objetivo": objetivo, "ruedas": meses * 21}
            ficha = ficha_frio.ficha(vel_[-400:], entrada, pl_, estructura.leer(vel_[-300:], entrada, t.get("grupo")) or {}, [],
                                     t.get("grupo"), None, nots, t.get("variacion"), _fde(almacen, tk) if t.get("grupo") == "cedears" else None)
            ficha_txt = ficha_frio.texto(ficha) if ficha else ""
        except Exception as ex_f:
            print(f"[posiciones] ficha {tk}: {ex_f}")
        try:
            from ..nucleo.config import config as _cfg
            tope_rp = (_cfg().get("riesgo") or {}).get("riesgo_pais_tope_bancos")
        except Exception:
            tope_rp = None
        frenos = frenos_caida(c["tipo"], sector(tk), t.get("grupo"), riesgo_pais_tope(ctx), tope_rp,
                              ficha, " ".join(n.get("texto") or "" for n in nots))
        fund_ = None
        if t.get("grupo") == "cedears":
            try:
                from .fundamentos import de as _fde2
                fund_ = _fde2(almacen, tk)
            except Exception:
                fund_ = None
        frenos += frenos_perdida(c["tipo"], t.get("grupo"), fund_)
        frenos += frenos_mesa(ficha, debates.get(tk), hoy_s)
        frenos += frenos_concentracion(tk, list(mias) + [p["ticker"] for p in previas if p.get("linea") == "posicion"
                                                         and p.get("fecha", "") >= (hoy - timedelta(days=20)).isoformat()
                                                         and p.get("decision") in ("aprobada", "pendiente")] + [o["ticker"] for o in out])
        hist_ = None
        if not frenos and c["tipo"] in ("panico", "rebote"):
            # 14/12 (Clau: "en qué casos ante pánico subió"): solo se propone si los casos de la historia que se parecen
            # al de hoy (gana o pierde plata, motivo de la caída, mercado, tendencia, tamaño, valuación) tuvieron ventaja.
            try:
                from . import panico_historia as _PH
                kw_ = {}
                if t.get("grupo") == "acciones":
                    from ..datos import gratis as _g
                    kw_ = {"velas_arg": ctx.cache.velas(tk), "ccl": _g.ccl_historico(),
                           "riesgo_pais": riesgo_pais_tope(ctx), "tope_rp": tope_rp}
                hist_ = _PH.juzgar(tk, c["tipo"], "acciones" if t.get("grupo") == "acciones" else "cedears", hoy, almacen, **kw_)
            except Exception as ex_h:
                hist_ = {"ok": False, "motivo": f"no se pudo comparar con la historia ({ex_h})", "frase": "", "grupo": ""}
            if not hist_["ok"]:
                frenos.append("en la historia, los casos parecidos" + (f" ({hist_['grupo']})" if hist_.get("grupo") else "")
                              + f" no tuvieron ventaja: {hist_['motivo']}")
            else:
                por_que += (f" 📜 Casos parecidos al de hoy ({hist_['grupo']}): {hist_['frase']}. Es de los pocos grupos de pánico"
                            " que en 10 años le ganaron a comprar en cualquier momento.")
        if frenos:
            print(f"[posiciones] {tk}: no se propone: {'; '.join(frenos)}")
            continue
        try:
            from .biblioteca import revision_libros
            libros = revision_libros(almacen, tk, t.get("grupo"))
        except Exception:
            libros = []
        plan = {"ticker": tk, "lado": "compra", "entrada": round(entrada, 2), "stop": stop, "objetivo": objetivo, "tamano_r": 1.0,
                "vence": (hoy + timedelta(days=30 * meses)).isoformat(), "riesgo_pct": round(riesgo_u / entrada * 100, 1),
                "recompensa_pct": round((objetivo / entrada - 1) * 100, 1)}
        out.append({"id": hashlib.sha1(f"pos{hoy_s}{tk}".encode()).hexdigest()[:10], "ticker": tk, "sector": sector(tk),
                    "linea": "posicion", "tipo_posicion": c["tipo"], "meses": meses, "plan": plan, "fecha": hoy_s, "hora": hora,
                    "decision": "pendiente", "precio_al_proponer": pr, "cantidad_sugerida": cant,
                    "monto_sugerido": round(cant * entrada) if cant else None, "confianza": "media",
                    "resumen_jefe": por_que + (f" {f_}" if f_ else "") + " La alarma escalonada deja correr la ganancia.",
                    "senales": [{"agente": "posiciones", "direccion": 1, "fuerza": 0.6, "texto": por_que}],
                    "riesgo": {"ok": True, "tamano_r": 1.0, "motivos": [], "avisos": [f"Diferencia entre puntas {sp:.1f}%." if sp else ""]},
                    "seguimiento": {"estado": "pendiente"}, "ficha_frio": ficha, "ficha_txt": ficha_txt, "libros": libros,
                    "noticias": nots,
                    "fundamentos": {"eps_12m": (fund_ or {}).get("eps_12m")} if fund_ else None,
                    "historia_panico": {k: hist_.get(k) for k in ("ok", "frase", "grupo")} if hist_ else None})
    return out
