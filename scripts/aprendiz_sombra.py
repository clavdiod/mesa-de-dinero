"""El Aprendiz, EN SOMBRA (28/12): entrena, anota los elegidos de la semana y mide los anteriores. Ver mesa/agentes/aprendiz.py.

Solo fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin secretos, sin la base de la mesa ni la cartera.
Guarda en la carpeta que se le pasa (la rama `sombra-aprendiz`): una anotación por semana y grupo (nunca se pisa), informe.json e INFORME.md.
Uso: PYTHONPATH=. python scripts/aprendiz_sombra.py CARPETA
Modelo, datos y plazo son los de la prueba con la historia (rama claude/prueba-aprendizaje). Si se cambian, la cuenta empieza de cero.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import HistGradientBoostingRegressor

from mesa.agentes import aprendiz as AP
from mesa.datos import gratis
from mesa.nucleo.reloj import ahora

VERSION, H, PASO = "1", AP.PLAZO, 5
BONOS = ["AL29", "AL30", "AL35", "AE38", "AL41", "GD29", "GD30", "GD35", "GD38", "GD41", "GD46"]
# canje 2020: tasa anual que rige desde cada julio y amortizaciones (primera fecha, primera cuota, resto)
TASA = {"29": {2020: 1.0}, "30": {2021: .5, 2023: .75, 2027: 1.75}, "35": {2021: 1.125, 2022: 1.5, 2023: 3.625, 2024: 4.125, 2027: 4.75, 2028: 5.0},
        "38": {2021: 2.0, 2022: 3.875, 2023: 4.25, 2024: 5.0}, "41": {2021: 2.5, 2022: 3.5}, "46": {2021: 1.125, 2022: 1.5, 2023: 3.625, 2024: 4.125, 2027: 4.375, 2028: 5.0}}
AMORT = {"29": ("2025-01-09", 10.0, 10.0), "30": ("2024-07-09", 4.0, 8.0), "46": ("2025-01-09", 100 / 44, 100 / 44)}
GRUPOS = {"cedears": {"entrada": "O", "monto": 0, "hoja": 300, "piso": 15, "k": None}, "acciones": {"entrada": "C", "monto": 1e5, "hoja": 100, "piso": 12, "k": None},
          "bonos": {"entrada": "C", "monto": 0, "hoja": 100, "piso": 8, "k": 3}}


def rol(X, n, f): return getattr(pd.DataFrame(X).rolling(n, min_periods=n), f)().to_numpy()


def atras(X, n):
    Y = np.full_like(X, np.nan); Y[n:] = X[:-n]
    return Y


def puesto(X): return pd.DataFrame(X).rank(axis=1, pct=True).to_numpy()


def pagos(tk, hoy):
    """Pagos contractuales (fecha, % del VN original). Los futuros se controlan contra config/bonos_flujos.yaml en los tests."""
    s, res, out = tk[-2:], 100.0, []
    for y in range(2021, hoy.year + 2):
        for m in ("01", "07"):
            f = f"{y}-{m}-09"; t = [v for k, v in sorted(TASA[s].items()) if k <= y - 1]; i = (t[-1] if t else .125) / 2 * res / 100
            am = 0.0 if s not in AMORT or f < AMORT[s][0] else AMORT[s][1] if f == AMORT[s][0] else AMORT[s][2]
            out.append((f, i + am)); res -= am
    return out


def con_pagos(velas, pg, hoy):
    """Precio con los pagos reinvertidos: sin esto, cada pago parece una caída."""
    fe = [x["fecha"] for x in velas]; cu = {}
    for f, p in pg:
        prev = [x for x in fe if x < f]; k = 1 if f >= "2024-06" else 2  # último día que paga: 24 hs desde 06/2024, antes 48 hs
        if len(prev) > k and f <= hoy.isoformat(): cu[prev[-k]] = p  # los pagos que todavía no llegaron no se tocan
    fac, out = 1.0, []
    for n, x in enumerate(velas):
        if n and x["fecha"] in cu: fac *= (x["cierre"] + cu[x["fecha"]]) / x["cierre"]
        out.append({"fecha": x["fecha"], "o": x["apertura"] * fac, "h": x["maximo"] * fac, "l": x["minimo"] * fac, "c": x["cierre"] * fac, "v": x["volumen"]})
    return out


def panel(series, cal):
    tks = sorted(series); d = {k: pd.DataFrame({t: pd.Series({x["fecha"]: x.get(c) or np.nan for x in series[t]}, dtype=float) for t in tks}).reindex(cal) for k, c in zip("OHLCV", "ohlcv")}
    malo = np.log(d["C"] / d["C"].ffill().shift()).abs() > 1.1  # dato roto: se descarta el papel hasta ahí
    for j, t in enumerate(tks):
        m = np.flatnonzero(malo[t].to_numpy())
        if len(m):
            for k in d: d[k].iloc[: m[-1] + 1, j] = np.nan
    C = d["C"].ffill()
    for k in "OHL": d[k] = d[k].where(d["C"].notna(), C).fillna(C)
    d["V"] = d["V"].where(d["C"].notna(), 0).fillna(0).where(C.notna()); d["C"] = C
    return {k: v.to_numpy(float) for k, v in d.items()}, tks


def futuro(P, g):
    F = np.full_like(P["C"], np.nan); E = P[g["entrada"]]; F[:-H] = (P["C"][H:] / E[1: len(E) - H + 1] - 1) * 100
    op = np.zeros_like(P["C"], bool); op[:-1] = P["V"][1:] > 0
    return np.where(op, np.clip(F, -80, 150), np.nan)


def rasgos(P, activo):
    C, HI, L, V = (P[k] for k in "CHLV")
    with np.errstate(all="ignore"):
        l = np.log(C); d = l - atras(l, 1); em = lambda x: pd.DataFrame(np.nan_to_num(x)).ewm(span=27, adjust=False).mean().to_numpy(); up, dn = em(np.maximum(d, 0)), em(np.maximum(-d, 0))
        f = [l - atras(l, n) for n in (1, 5, 20, 60, 120)] + [atras(l, 20) - atras(l, 250), rol(d, 20, "std"), rol(d, 60, "std"), l - np.log(rol(HI, 250, "max")), l - np.log(rol(L, 250, "min")),
             l - np.log(rol(C, 50, "mean")), l - np.log(rol(C, 200, "mean")), up / (up + dn + 1e-12), np.log(rol(V, 20, "mean") + 1) - np.log(rol(V, 60, "mean") + 1)]
        m = pd.Series(np.nanmean(np.clip(d, -.3, .3), axis=1))
    mk = [m.rolling(20).sum().to_numpy(), m.rolling(20).std().to_numpy()]
    return np.stack([puesto(np.where(activo & np.isfinite(x), x, np.nan)) for x in f] + [np.repeat(x[:, None], C.shape[1], 1) for x in mk], 2)


def elegir(P, tks, g):
    """Entrena con todo lo que ya terminó y puntúa la última rueda. Devuelve (elegidos, grupo, casos con los que aprendió)."""
    act = (rol((P["V"] > 0).astype(float), 20, "sum") >= 15) & np.isfinite(P["C"])
    if g["monto"]: act &= rol(P["C"] * P["V"], 20, "mean") >= g["monto"]
    X = rasgos(P, act); Y = puesto(np.where(act, futuro(P, g), np.nan)); T = len(Y); dias = np.arange(260, T - H, PASO); ok = np.isfinite(X).all(2); m = ok[dias] & np.isfinite(Y[dias])
    o = np.flatnonzero(ok[-1])
    if len(o) < g["piso"] or m.sum() < 600: raise RuntimeError(f"pocos datos: {len(o)} papeles, {int(m.sum())} casos")
    mod = HistGradientBoostingRegressor(max_depth=3, max_iter=150, learning_rate=.05, min_samples_leaf=g["hoja"], l2_regularization=1.0, early_stopping=False, random_state=0).fit(X[dias][m], Y[dias][m])
    s = mod.predict(X[-1, o]); k = g["k"] or max(3, len(o) // 10); q = o[np.argsort(-s, kind="stable")]
    return [tks[j] for j in q[:k]], sorted(tks[j] for j in o), int(m.sum())


def datos(nombre, hoy):
    """Velas hasta ayer (nunca la rueda en curso) y su calendario."""
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.fundamentos import NO_EMPRESA
    from mesa.agentes.posiciones import APALANCADOS
    tope = hoy.isoformat(); corta = lambda v: [x for x in v if "2002" <= x["fecha"] < tope]
    vivos = lambda u: {str(x["symbol"]).upper() for x in gratis._S.get(f"https://data912.com/live/{u}", timeout=30).json()}
    if nombre == "bonos":
        s = {t: con_pagos(corta(gratis.data912_historial("bonds", t + "D")), pagos(t, hoy), hoy) for t in BONOS}; s = {t: v for t, v in s.items() if len(v) > 320}
        return s, sorted({x["fecha"] for v in s.values() for x in v})
    if nombre == "acciones":
        from mesa.agentes import anticipadores as AA
        xs = vivos("arg_stocks"); s = AA.datos_arg(sorted({t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"}), 20)[0]
        s = {t: corta(v) for t, v in s.items()}; cu = pd.Series([x["fecha"] for v in s.values() for x in v]).value_counts()
        return s, sorted(cu[cu >= min(20, len(s) * .3)].index)
    xs = vivos("arg_cedears"); tk = sorted({t for t in xs if t.isalpha() and not (t[-1] in "DCB" and t[:-1] in xs)} - COBERTURAS - APALANCADOS - NO_EMPRESA)
    with ThreadPoolExecutor(6) as ex: s = {t: w for t, v in zip(tk, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "max"), tk)) if len(w := corta(v)) > 320}
    return s, [x["fecha"] for x in corta(gratis.yahoo_ohlcv("SPY", "max"))]


def anotar(carpeta: Path, nombre, fecha, elegidos, grupo, casos):
    """Una anotación por semana. Si ya hay una de esta semana, no se toca (así no se puede elegir después de ver el resultado)."""
    d = carpeta / "anotaciones"; d.mkdir(parents=True, exist_ok=True); sem = "%d-%02d" % date.fromisoformat(fecha).isocalendar()[:2]
    if any(json.loads(p.read_text(encoding="utf-8"))["semana"] == sem for p in d.glob(f"*-{nombre}.json")): return False
    (d / f"{fecha}-{nombre}.json").write_text(json.dumps({"fecha": fecha, "semana": sem, "anotado": ahora().isoformat(timespec="minutes"), "version": VERSION, "elegidos": elegidos, "grupo": grupo, "casos": casos}, ensure_ascii=False), encoding="utf-8")
    return True


def main(carpeta):
    carpeta = Path(carpeta); hoy = ahora().date(); inf = {"actualizado": ahora().isoformat(timespec="minutes"), "version": VERSION, "grupos": {}, "errores": {}}; md = [f"# El Aprendiz, en sombra ({hoy:%d/%m/%Y})", "", "No son recomendaciones: con la historia no pasó el examen.", ""]
    for nombre, g in GRUPOS.items():
        try:
            s, cal = datos(nombre, hoy)
            if not cal or (hoy - date.fromisoformat(cal[-1])).days > 6: raise RuntimeError(f"datos viejos: {cal[-1] if cal else 'nada'}")
            P, tks = panel(s, cal); el, gr, casos = elegir(P, tks, g); nueva = anotar(carpeta, nombre, cal[-1], el, gr, casos)
        except Exception as ex:
            inf["errores"][nombre] = f"{type(ex).__name__}: {ex}"[:200]; md += [f"## {AP.NOMBRE[nombre]}", f"No se pudo: {inf['errores'][nombre]}", ""]; print("ERROR", nombre, inf["errores"][nombre]); continue
        co = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((carpeta / "anotaciones").glob(f"*-{nombre}.json"))]; co = [c for c in co if c["version"] == VERSION]
        nan = lambda M: {t: [None if x != x else float(x) for x in M[:, j]] for j, t in enumerate(tks)}; E, C = nan(P[g["entrada"]]), nan(P["C"])
        ms = [m for c in co if (m := AP.medir(c, cal, E, C))]; se = AP.semanas(co, cal, C); x = inf["grupos"][nombre] = {"ultima": {k: co[-1][k] for k in ("fecha", "elegidos")}, "nueva": nueva, "anotaciones": len(co), "medidas": ms, "semanas": se, "semaforo": AP.semaforo(se), "datos_hasta": cal[-1]}
        md += [f"## {AP.NOMBRE[nombre]}", f"Última anotación ({co[-1]['fecha']}): {', '.join(co[-1]['elegidos'])}. Grupo de {len(co[-1]['grupo'])}.", f"Lectura: {x['semaforo']['texto']}.", "", "| Anotación | Ruedas | Elegidos % | Grupo % | Neto % |", "|---|---|---|---|---|"]
        md += [f"| {m['fecha']} | {m['ruedas']}{' ✔' if m['cerrada'] else ''} | {m['elegidos']} | {m['grupo']} | {m['neto']} |" for m in ms[-20:]] + [""]; print(nombre, "hasta", cal[-1], "grupo", len(gr), "casos", casos, "nueva", nueva, "elegidos", el)
    (carpeta / "informe.json").write_text(json.dumps(inf, ensure_ascii=False, indent=1), encoding="utf-8"); (carpeta / "INFORME.md").write_text("\n".join(md), encoding="utf-8")
    if not inf["grupos"]: raise SystemExit("ningún grupo se pudo calcular")


if __name__ == "__main__":
    main(sys.argv[1])
