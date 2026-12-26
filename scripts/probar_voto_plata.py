"""26/12/2026 (pedido de Clau): ¿conviene que el voto de cada analista pese por la PLATA que deja y no por el % de aciertos?

SOLO PRUEBA: no escribe nada en la base (el almacén queda bloqueado para escritura), no usa IOL ni IA. Los logs son públicos:
solo se imprimen promedios por analista, nada de la cartera.

Definido ANTES de mirar resultados
  Formas de pesar el voto (todas con lo que se sabía ese día: solo señales ya vencidas, 30 o más casos; si no, x1):
    aciertos  = el Comité de hoy: 1 + (acierto - 50%) x 4, entre 0,4 y 2; con menos de 35% de aciertos, 0.
    plata     = 1 + ganancia promedio neta de comisión / 2, entre 0,4 y 2. Se acerca a x1 si hay pocos días de datos (d / (d + 20)).
                Menos de 35% de aciertos Y pierde plata: 0.
    calib_hoy = la calibración de hoy (x0,3 si acierta 50% o menos, aunque gane).
    calib_sin = la misma, sin ese castigo por aciertos.
    iguales   = todos x1 (control: si no se le gana a esto, el peso no aporta).
  Compra aprobada, como en el Comité: 2 familias a favor, peso a favor >= 1 y >= 1,6 veces el peso en contra.
  Medida principal: ganancia a 10 ruedas de las compras aprobadas menos el promedio de su grupo ese día. Un promedio por día.
  Diferencia plata - aciertos con bloques de 10 fechas al azar (2.000 veces). Se cambia solo si el rango del 90% queda arriba de 0
  y ninguna de las dos mitades del período da negativo.
RESULTADO (26/12/2026, corrida 51971991238): NO pasa. Plata menos aciertos, contra el grupo, a 10 ruedas (rango del 90%):
  vivo +0,05 (-0,11 a 0,19; 23 fechas) · base -0,15 (-0,87 a 0,77) · CEDEARs 5 años -1,47 (-2,45 a -0,45) · argentinas 10 años +0,75 (-0,45 a 2,20).
  calib_sin dio igual que calib_hoy en los cuatro: ningún analista ganaba plata acertando 50% o menos.
  Aciertos tampoco le gana a "iguales". No incluye la libreta de pronósticos ni los filtros que vienen después del Comité.
Datos: (1) señales reales en vivo de todos los analistas; (2) base de la mesa y (3) CEDEARs 5 años en dólares y (4) acciones argentinas
  10 años en dólares CCL, donde solo se pueden rehacer Técnico, Historiador, Fuerza relativa y Economista (2 a 4).
"""
import json, sys, time
from collections import defaultdict

import numpy as np

from mesa.agentes import comite
from mesa.nucleo import calibracion
from mesa.nucleo.familias import familia

COM, H, MIN = 1.2, 10, 30
ESQ = ("aciertos", "plata", "calib_hoy", "calib_sin", "iguales")
RNG = np.random.default_rng(20261226)


def peso(e, casos, ac, suma, dias):
    if e == "iguales" or casos < MIN:
        return 1.0
    hit, neta = ac / casos, suma / casos - COM
    if e == "aciertos":
        return 0.0 if hit < 0.35 else comite._peso(hit)
    if e == "plata":
        if hit < 0.35 and neta <= 0:
            return 0.0
        w = max(0.4, min(2.0, 1 + neta / 2))
        return 1 + (w - 1) * dias / (dias + 20)
    if e == "calib_hoy":
        return calibracion.factor({"casos": casos, "aciertos": ac, "suma_ret": suma})
    return 0.3 if neta <= 0 else max(0.3, min(1.5, 0.5 + neta / 2))


def futuros(velas):
    """fecha -> (retorno % a H ruedas, fecha en que se conoce)"""
    v = [x for x in velas if x.get("cierre")]
    return {v[i]["fecha"]: ((v[i + H]["cierre"] / v[i]["cierre"] - 1) * 100, v[i + H]["fecha"]) for i in range(len(v) - H)}


def simular(nombre, senales, fut, grupo):
    """senales: [(ticker, fecha, agente, dir*fuerza)]"""
    base = defaultdict(list)
    for tk, d in fut.items():
        for f, (r, _) in d.items():
            if abs(r) < 80:
                base[(grupo.get(tk), f)].append(r)
    base = {k: float(np.mean(x)) for k, x in base.items() if len(x) >= 5}
    por_dia, maduran = defaultdict(lambda: defaultdict(dict)), []
    for tk, f, ag, x in senales:
        r = (fut.get(tk) or {}).get(f)
        if not x or not r or abs(r[0]) >= 80 or (grupo.get(tk), f) not in base:
            continue
        if abs(x) > abs(por_dia[f][tk].get(ag, 0)):
            por_dia[f][tk][ag] = x
    for f, tks in por_dia.items():
        for tk, ags in tks.items():
            for ag, x in ags.items():
                maduran.append((fut[tk][f][1], f, ag, fut[tk][f][0] * (1 if x > 0 else -1)))
    maduran.sort()
    est = defaultdict(lambda: [0, 0, 0.0, set()])
    k, filas = 0, []
    for f in sorted(por_dia):
        while k < len(maduran) and maduran[k][0] <= f:
            _, f0, ag, ret = maduran[k]; k += 1
            s = est[ag]; s[0] += 1; s[1] += ret > 0; s[2] += ret; s[3].add(f0)
        if not any(s[0] >= MIN for s in est.values()):
            continue
        W = {e: {ag: peso(e, s[0], s[1], s[2], len(s[3])) for ag, s in est.items()} for e in ESQ}
        for tk, ags in por_dia[f].items():
            r = fut[tk][f][0]
            fila = {"f": f, "tk": tk, "r": r, "x": r - base[(grupo.get(tk), f)]}
            for e in ESQ:
                fam = {}
                for ag, x in ags.items():
                    v = x * min(W[e].get(ag, 1.0), comite.SOLO_CONFIRMA.get(ag, 9))
                    if v and abs(v) > abs(fam.get(familia(ag), 0)):
                        fam[familia(ag)] = v
                fa, co = sum(v for v in fam.values() if v > 0), -sum(v for v in fam.values() if v < 0)
                fila[e] = sum(v > 0 for v in fam.values()) >= 2 and fa >= 1.0 and fa >= 1.6 * co
                fila["s_" + e] = fa - co
            filas.append(fila)
    fechas = sorted({x["f"] for x in filas})
    out = {"datos": nombre, "fechas": len(fechas), "desde": fechas[0] if fechas else None, "hasta": fechas[-1] if fechas else None, "votos": len(filas)}
    out["analistas"] = {ag: {"casos": s[0], "acierto": round(s[1] / s[0] * 100), "prom_neto": round(s[2] / s[0] - COM, 2),
                             **{e: round(peso(e, s[0], s[1], s[2], len(s[3])), 2) for e in ESQ[:4]}} for ag, s in sorted(est.items())}
    if len(fechas) < 5:
        out["aviso"] = "muy pocas fechas"
        return out

    def ficha(xs):
        if not xs:
            return {"n": 0}
        r = np.array([x["r"] for x in xs]) - COM
        return {"n": len(xs), "neto": round(float(r.mean()), 2), "vs_grupo": round(float(np.mean([x["x"] for x in xs])), 2),
                "suben": round(float((r > 0).mean() * 100)), "gana": round(float(r[r > 0].mean()), 1) if (r > 0).any() else 0,
                "pierde": round(float(r[r <= 0].mean()), 1) if (r <= 0).any() else 0}
    out["aprobadas"] = {e: ficha([x for x in filas if x[e]]) for e in ESQ}

    def por_fecha(e):
        d = defaultdict(list)
        for x in filas:
            if x[e]:
                d[x["f"]].append(x["x"])
        return np.array([np.sum(d[f]) if f in d else 0.0 for f in fechas]), np.array([len(d.get(f, ())) for f in fechas])

    def rango(a, b):
        (sa, na), (sb, nb) = por_fecha(a), por_fecha(b)
        T, L = len(fechas), min(10, max(2, len(fechas) // 4))
        idx = (RNG.integers(0, T, (2000, T // L + 1))[:, :, None] + np.arange(L)).reshape(2000, -1)[:, :T] % T
        with np.errstate(all="ignore"):
            d = sa[idx].sum(1) / na[idx].sum(1) - sb[idx].sum(1) / nb[idx].sum(1)
            m = T // 2
            mit = [float(sa[z].sum() / na[z].sum() - sb[z].sum() / nb[z].sum()) for z in (slice(0, m), slice(m, T))]
            dif = float(sa.sum() / na.sum() - sb.sum() / nb.sum())
        d = d[np.isfinite(d)]
        return {"dif": round(dif, 2), "rango90": [round(float(q), 2) for q in np.percentile(d, [5, 95])] if len(d) else None,
                "mitades": [round(z, 2) for z in mit]}
    out["plata_vs_aciertos"] = rango("plata", "aciertos")
    out["plata_vs_iguales"] = rango("plata", "iguales")
    out["aciertos_vs_iguales"] = rango("aciertos", "iguales")
    out["calib_sin_vs_hoy"] = rango("calib_sin", "calib_hoy")
    out["entran_con_plata"] = ficha([x for x in filas if x["plata"] and not x["aciertos"]])
    out["salen_con_plata"] = ficha([x for x in filas if x["aciertos"] and not x["plata"]])
    ic = {}
    for e in ESQ:  # ¿el puntaje ordena bien los papeles de cada día? (correlación de rangos)
        cs = []
        for f in fechas:
            z = [x for x in filas if x["f"] == f]
            if len(z) >= 8 and len({round(x["s_" + e], 4) for x in z}) > 2:
                a = np.argsort(np.argsort([x["s_" + e] for x in z])); b = np.argsort(np.argsort([x["r"] for x in z]))
                cs.append(np.corrcoef(a, b)[0, 1])
        ic[e] = round(float(np.mean(cs)), 3) if cs else None
    out["orden"] = ic
    return out


def rehacer(series, grupos, params, macro, paso):
    """Las opiniones de la historia, viendo como mucho las últimas 400 ruedas (lo que la mesa tiene guardado)."""
    class Corta(calibracion._CacheHasta):
        def velas(self, tk):
            i = self.h.get(tk)
            return self.s[tk][max(0, i - 400):i] if i else []
    reg, viejo = [], calibracion._CacheHasta
    calibracion._CacheHasta = Corta
    try:
        calibracion.entrenar_con_historia(series, grupos, params, macro=macro, registro=reg, paso=paso)
    finally:
        calibracion._CacheHasta = viejo
    return reg


def a_velas(f):
    return [{"fecha": x["fecha"], "cierre": x["c"], "maximo": x["h"], "minimo": x["l"], "apertura": x.get("o") or x["c"], "volumen": x.get("v") or 0} for x in f]


def informar(clave, d):
    t = json.dumps(d, ensure_ascii=False, default=float)
    print(f"::notice title={clave}::{t}", flush=True)


def main():
    from mesa.datos import gratis
    from mesa.datos.cache import CacheHistorico
    from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto
    a = almacen_por_defecto()

    def no(*_, **__):
        raise RuntimeError("prueba de solo lectura: no se escribe en la base")
    a.put = no
    if isinstance(a, AlmacenWorker):
        a.s.put = a.s.post = a.s.delete = no
    cache = CacheHistorico(a)
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    grupos = {tk: x[4] for tk, x in panel.items()}
    params = a.get("params/agentes") or {}

    # 0) quiénes están perjudicados HOY
    stats, lib = a.get("ranking/stats") or {}, a.get("pronosticos/libreta") or []
    hoy = comite.pesos_vivos(lib, stats)
    cal = a.get("ranking/calibracion") or {}
    diag = {}
    for ag in sorted(set(hoy) | set(cal)):
        h = (stats.get(ag) or {}).get("10") or {} if isinstance(stats.get(ag), dict) else {}
        n = h.get("casos", 0)
        dias = len((stats.get(ag) or {}).get("dias10") or {})
        c = cal.get(ag) or {}
        diag[ag] = {"comite": (hoy.get(ag) or {}).get("peso"), "comite_fuente": (hoy.get(ag) or {}).get("fuente"), "acierto_comite": (hoy.get(ag) or {}).get("acierto"),
                    "casos10": n, "acierto10": round(h["aciertos"] / n * 100) if n else None, "neto10": round(h["suma_ret"] / n - COM, 2) if n else None, "dias": dias,
                    "plata": round(peso("plata", n, h["aciertos"], h["suma_ret"], dias), 2) if n >= MIN else None,
                    "calib": c.get("factor"), "calib_fuente": c.get("fuente"), "calib_acierto": c.get("acierto_pct"), "calib_prom": c.get("esperanza_pct"), "calib_casos": c.get("casos")}
    informar("hoy", diag)

    def correr(nombre, fn):
        t0 = time.time()
        try:
            informar(nombre, {**fn(), "seg": round(time.time() - t0)})
        except Exception as ex:
            import traceback; traceback.print_exc()
            informar(nombre, {"error": f"{type(ex).__name__}: {ex}"[:300]})

    def vivo():
        sen = []
        for k in a.listar("senales/"):
            k = k if isinstance(k, str) else k.get("name", "")
            for s in (a.get(k) or {}).values():
                sen.append((s["ticker"], k.split("/")[-1], s["agente"], s["dir"] * float(s.get("fuerza") or 0.6)))
        tks = {s[0] for s in sen} | {t for t in cache.indice if grupos.get(t) in ("acciones", "cedears")}
        return simular("vivo", sen, {tk: futuros(cache.velas(tk)) for tk in tks}, grupos)
    correr("vivo", vivo)

    macro = gratis.series_macro()

    def base():
        ser = {tk: cache.velas(tk) for tk in cache.indice if grupos.get(tk) in ("acciones", "cedears")}
        return simular("base", rehacer(ser, grupos, params, macro, 2), {tk: futuros(v) for tk, v in ser.items()}, grupos)
    correr("base", base)

    def cedears():
        from concurrent.futures import ThreadPoolExecutor
        from mesa.cierre import _universo_cedears
        uni = _universo_cedears(a)
        with ThreadPoolExecutor(8) as ex:
            ser = {tk: a_velas(f) for tk, f in zip(uni, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "5y"), uni)) if len(f) > 300}
        g = {tk: "cedears" for tk in ser}
        return simular("cedears", rehacer(ser, g, params, None, 5), {tk: futuros(v) for tk, v in ser.items()}, g)
    correr("cedears", cedears)

    def arg():
        from mesa.agentes.anticipadores import datos_arg
        acc = datos_arg([tk for tk, g in grupos.items() if g == "acciones"], 10, None)[0]
        ser = {tk: a_velas(f) for tk, f in acc.items()}
        g = {tk: "acciones" for tk in ser}
        return simular("arg", rehacer(ser, g, params, None, 5), {tk: futuros(v) for tk, v in ser.items()}, g)
    correr("arg", arg)


if __name__ == "__main__":
    main()
