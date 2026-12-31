"""30/12/2026 (pedido de Clau: "ampliá los años de historia en lo posible"). El semáforo argentino, en los años anteriores y con el índice que la mesa usa en vivo.
SOLO PRUEBA, fuentes públicas (Yahoo, argentinadatos) y la serie del Merval ya guardada en la mesa (solo lectura). Sin IOL ni IA. NO mezclar en main.

Definido ANTES de mirar. Las dos señales no cambian: índice en dólares debajo de su media de 200 ruedas; riesgo país (del día anterior) arriba de su promedio de 250.
Se cuenta igual que antes: baja fuerte = cae 1,5 u antes de cerrar 0,5 u arriba, en 60 ruedas.
ÍNDICES: A) promedio de ADR argentinos en Nueva York, desde 1993 (dólares de verdad; 2 papeles o más).  B) Merval en dólares, desde 1996 (antes de 2002, 1 peso = 1 dólar). Es el que usaría la mesa.
EXAMEN NUEVO: todo lo anterior al 18/12/2000, que el estudio pasado no tenía (A desde 1994, B desde 1997).
  SE CONFIRMA si la baja es más frecuente con la señal en el examen nuevo (A y B) y, en toda la historia del Merval, el rango 99% (por semestres) queda sobre cero con las dos mitades del mismo signo.
  Con riesgo país (existe desde 1999) solo se puede mirar toda la historia, no el examen nuevo.
LAS DOS JUNTAS: ninguna, una o las dos encendidas, en el Merval.
OTROS PAÍSES (informa): la señal del índice en fondos de países en dólares, desde 1996: ¿es algo general o solo argentino?
También: cuánto rindió el índice en las 60 ruedas siguientes y el peor 5%.
"""
import json, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=False)
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teoria_dabul as TD
import teoria_dabul_arg as TA
from teoria_dabul import dice, r2

NUEVO = "2000-12-18"
ADR = ["YPF", "TEO", "TGS", "BBAR", "IRS", "CRESY", "GGAL", "BMA", "PAM", "EDN", "CEPU", "SUPV", "LOMA"]
PAISES = {"EWZ": "Brasil", "EWW": "México", "ECH": "Chile", "EPU": "Perú", "EZA": "Sudáfrica", "TUR": "Turquía", "EWY": "Corea", "EWT": "Taiwán", "EWM": "Malasia", "EWS": "Singapur", "EWH": "Hong Kong", "EWP": "España", "EWI": "Italia"}


def cuenta(nom, s, c, desde="0", hasta="9", rango=True):
    """s: índice (fecha -> valor); c: señal de peligro (True/False/NaN), conocida al cierre de cada día."""
    G = s.to_numpy(float)[:, None]; E = TD.etapas(G); fe = np.array(s.index); F = np.full(len(s), np.nan); F[:-61] = (G[61:, 0] / G[1:-60, 0] - 1) * 100; c = c.reindex(s.index)
    ok = np.isfinite(E["baja"][:, 0]) & np.isfinite(F) & c.notna().to_numpy() & (fe >= desde) & (fe < hasta)
    if ok.sum() < 250: dice(nom, {"pocos": int(ok.sum())}); return None
    k = c[ok].astype(bool).to_numpy(); sem = TD.semestres(fe[ok]); u, inv = np.unique(sem, return_inverse=True); R = np.random.default_rng(20261235); i = R.integers(0, len(u), (6000, len(u))); f = {"desde": fe[ok][0], "hasta": fe[ok][-1], "dias": int(ok.sum()), "con_senal_pct": r2(k.mean() * 100)}
    for e, y in (*((e, E[e][ok, 0] * 100) for e in ("baja", "suba")), ("rinde_60", F[ok])):
        z = None
        if rango:
            a, n, b, m = (np.bincount(inv, w, len(u)) for w in (y * k, k.astype(float), y * ~k, (~k).astype(float)))
            with np.errstate(all="ignore"): z = [r2(v) for v in np.nanpercentile(a[i].sum(1) / n[i].sum(1) - b[i].sum(1) / m[i].sum(1), [.5, 99.5])]
        h = np.arange(len(y)) < len(y) // 2; f[e] = {"con_y_sin": [r2(y[k].mean()), r2(y[~k].mean())], "rango99": z, "mitades": [r2(y[h & k].mean() - y[h & ~k].mean()), r2(y[~h & k].mean() - y[~h & ~k].mean())]}
    p = lambda x: r2(np.sort(x)[: max(1, len(x) // 20)].mean()) if len(x) else None; f["peor5_rinde_con_y_sin"] = [p(F[ok][k]), p(F[ok][~k])]; dice(nom, f); return f


def merval_viejo(alm):
    """Agregado DESPUÉS de la primera corrida: Yahoo ya no trae el Merval de antes. Se busca en IOL (hasta 3 consultas) y en stooq."""
    from datetime import date
    from mesa.datos import gratis
    from mesa.datos.consumo import Consumo
    from mesa.datos.iol import IOL
    out = {}; c = Consumo(alm); iol = IOL(c, almacen=alm)
    for t in ("MERVAL", "MERV", "IMV"):
        try: v = {x["fecha"]: x["cierre"] for x in iol.historial(t, date(1990, 1, 1), date(2026, 12, 30), ajustada=False) if x.get("cierre")}
        except Exception as ex: print("IOL", t, type(ex).__name__); continue
        print("IOL", t, len(v), min(v) if v else None, max(v) if v else None)
        if len(v) > 1000: out["IOL " + t] = v; break
    c.guardar(); print("quedan", c.tope - c.total)
    for t in ("^mrv", "^merv"):
        try:
            x = [l.split(",") for l in gratis._S.get(f"https://stooq.com/q/d/l/?s={t}&i=d", timeout=30).text.splitlines()[1:]]; v = {l[0]: float(l[4]) for l in x if len(l) >= 5}; print("stooq", t, len(v), min(v) if v else None)
            if len(v) > 1000: out["stooq"] = v
        except Exception as ex: print("stooq", t, type(ex).__name__)
    return out


def media(s): m = s.rolling(200).mean(); return (s < m).where(m.notna())


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    from mesa.nucleo.almacen import almacen_por_defecto
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r)
    ser = lambda t: pd.Series({x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv(t, "max")}, dtype=float).sort_index()
    X = pd.DataFrame({t: ser(t) for t in ADR}).sort_index(); r = np.log(X / X.shift()).clip(-.6, .6); r = r.where(r.notna().sum(axis=1) >= 2).mean(axis=1).dropna(); A = np.exp(r.cumsum()); dice("ADR", {"desde": A.index[0], "papeles_por_anio": {k: int(v) for k, v in X.notna().sum(axis=1).groupby(X.index.str[:4]).median().items() if k <= "2001"}})
    Y = {l: gratis.yahoo_ohlcv(l + ".BA", "max") for l in TA.PAR}; adr = {a: gratis.yahoo_ohlcv(a, "max") for a in TA.PAR.values()}; mac = gratis.series_macro(40); of = pd.Series(mac["ccl"], dtype=float).sort_index(); ccl = TA.ccl_largo(Y, adr, of)
    alm = almacen_por_defecto(); vie = merval_viejo(alm); mv = AA.merval_pesos("max", alm); d0 = min(mv); [mv.update({f: x * mv[d0] / v[max(k for k in v if k <= d0)] for f, x in v.items() if f < min(mv)}) for v in vie.values() if min(v) < d0 <= max(v)]; mv = pd.Series(mv, dtype=float).sort_index(); mv = mv[mv > 0]; cc = ccl.reindex(sorted(set(ccl.index) | set(mv.index))).ffill().reindex(mv.index); cc[mv.index < ccl.index[0]] = 1.0; M = (mv / cc).dropna(); j = np.log(M / M.shift()).abs(); hue = pd.Series(pd.to_datetime(M.index)).diff().dt.days
    dice("MERVAL", {"desde": M.index[0], "hasta": M.index[-1], "ruedas": len(M), "saltos_mayores_25pct": {f: r2((M[f] / M.shift()[f] - 1) * 100) for f in j[j > .25].index}, "hueco_mas_largo_dias": int(hue.max()), "por_anio": {k: r2(v) for k, v in M.groupby(M.index.str[:4]).median().items()}})
    v = {}
    for n, s in (("ADR", A), ("MERVAL", M)):
        v[n, "nuevo"] = cuenta(n + "_EXAMEN_NUEVO", s, media(s), hasta=NUEVO); v[n, "todo"] = cuenta(n + "_TODO", s, media(s))
        for a, z in (("0", NUEVO), (NUEVO, "2009"), ("2009", "2019"), ("2019", "9")): cuenta(f"{n}_{a}_{z}", s, media(s), a, z, rango=False)
    rp = pd.Series(mac["riesgo_pais"], dtype=float).sort_index()
    def riesgo(s): q = rp.reindex(sorted(set(rp.index) | set(s.index))).ffill().reindex(s.index).shift(1); q[s.index < rp.index[0]] = np.nan; m = q.rolling(250).mean(); return (q > m).where(m.notna()), q, m
    rs, q, m = riesgo(M); w = cuenta("RIESGO_PAIS_MERVAL_TODO", M, rs); cuenta("RIESGO_PAIS_ADR_TODO", A, riesgo(A)[0])
    d = (media(M).astype(float) + rs.astype(float)); ok = d.notna()
    for k, n in ((0, "NINGUNA"), (1, "UNA"), (2, "LAS_DOS")): cuenta("LUCES_" + n, M, (d == k).where(ok))
    qa, ra, ma = riesgo(A); la = media(A).astype(float) + qa.astype(float); dice("AHORA_CON_ADR", "agregado despues de la primera corrida, porque el Merval viejo no esta")
    for k, n in ((0, "NINGUNA"), (1, "UNA"), (2, "LAS_DOS")): cuenta("LUCES_ADR_" + n, A, (la == k).where(la.notna()))
    aa = A.rolling(200).mean(); print("@@ HOY_ADR", {"fecha": A.index[-1], "contra_media_pct": r2((A.iloc[-1] / aa.iloc[-1] - 1) * 100), "dias_seguidos_abajo": int((A < aa)[::-1].cumprod().sum()), "dias_seguidos_riesgo_arriba": int(qa.dropna().astype(bool)[::-1].cumprod().sum())}, flush=True)
    t = v["MERVAL", "todo"]["baja"]; print("@@ VARA", {"nuevo_ADR": bool(v["ADR", "nuevo"] and np.subtract(*v["ADR", "nuevo"]["baja"]["con_y_sin"]) > 0), "nuevo_MERVAL": bool(v["MERVAL", "nuevo"] and np.subtract(*v["MERVAL", "nuevo"]["baja"]["con_y_sin"]) > 0), "todo_rango": t["rango99"][0] > 0, "todo_mitades": min(t["mitades"]) > 0,
          "riesgo_rango": w["baja"]["rango99"][0] > 0, "riesgo_mitades": min(w["baja"]["mitades"]) > 0}, flush=True)
    mm = M.rolling(200).mean(); print("@@ HOY", {"fecha": M.index[-1], "merval_usd": r2(M.iloc[-1]), "media200": r2(mm.iloc[-1]), "contra_media_pct": r2((M.iloc[-1] / mm.iloc[-1] - 1) * 100), "riesgo": float(rp.iloc[-1]), "riesgo_fecha": rp.index[-1], "riesgo_prom250": r2(m.iloc[-1])}, flush=True)
    ot = []
    for e, n in PAISES.items():
        s = ser(e)
        if len(s) > 1500 and (f := cuenta("PAIS_" + n, s, media(s), rango=False)): ot.append(np.subtract(*f["baja"]["con_y_sin"]))
    dice("OTROS_PAISES", {"paises": len(ot), "con_mas_bajas_bajo_la_media": int(sum(x > 0 for x in ot)), "diferencia_mediana": r2(np.median(ot))})
    for n, s in (("ADR", A), ("MERVAL", M)): print("@@G", json.dumps({"t": n, "f": list(s.index[::5]), "c": [float(f"{x:.4g}") for x in s.iloc[::5]], "m": [None if x != x else float(f"{x:.4g}") for x in s.rolling(200).mean().iloc[::5]], "tr": [[k[0], s.index[a], s.index[z]] for k, a, z in TD.tramos(s.to_numpy()[:, None], TD.etapas(s.to_numpy()[:, None]), list(s.index), 0, s.index[0])]}, default=int, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
