"""La Teoría Dabul v1, EN SOMBRA (30/12/2026): cada semana anota qué CEDEARs están por entrar en suba fuerte o en meseta, y mide si acertó.

No propone, no vota ni frena. Lo único que usa la mesa es el orden de CEDEARs (puestos.json), para el desempate que informa mesa/agentes/t_dabul.py. Solo fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin secretos, sin la base de la mesa ni la cartera.
Guarda en la carpeta que se le pasa (la rama `sombra-dabul`): una anotación por semana (nunca se pisa), informe.json e INFORME.md.
Uso: PYTHONPATH=. python scripts/dabul_sombra.py CARPETA [puestos]   ("puestos": solo actualiza el orden, sin anotar)

Desde el 01/01/2027 puestos.json trae también `orden_2`: la v1 junto con Dabul 2 (scripts/dabul_2.py), que es lo que usa el desempate; si Dabul 2 falla, queda el orden de la v1. Cada anotación
semanal guarda además el 10% mejor de las dos juntas (`juntas`) para medirlo hacia adelante. La cuenta de la v1 no cambia.

La v1 está congelada en config/dabul_v1.json: los papeles con los que aprendió (2003 a 2018) no cambian. Si se cambia algo, se sube VERSION y la cuenta empieza de cero.
Etapas, a 60 ruedas y con la medida de cada papel (u = desvío diario de 250 ruedas x raíz de 60): SUBA = +1,5 u antes de cerrar 0,5 u abajo; MESETA = nunca se aleja más de 0,8 u.
Elegidos: el 10% con más chance según el modelo. Cómo se mide, fijado antes de la primera anotación:
  ACIERTO: de cada anotación terminada, cuántos elegidos entraron en la etapa contra el resto del grupo.
  PLATA (suba): igual que el Aprendiz, contra el grupo y con 1,2% de costo, con su mismo semáforo (8 semanas mínimo; 3 veces el error para festejar).
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from mesa.agentes import aprendiz as AP
from mesa.datos import gratis
from mesa.nucleo.reloj import ahora
from scripts import aprendiz_sombra as S
from scripts import dabul_2 as D2
from scripts.aprendiz_sombra import atras, rol

VERSION, HP, ETAPAS = "1", AP.PLAZO, ("suba", "baja", "meseta")
CONFIG = Path(__file__).resolve().parents[1] / "config" / "dabul_v1.json"


def unidad(C):
    with np.errstate(all="ignore"): return rol(np.log(C / atras(C, 1)), 250, "std") * HP ** .5


def etapas(C):
    """1 si desde ese cierre arranca la etapa; NaN si todavía no se sabe."""
    T, N = C.shape; lc = np.log(C); u = unidad(C); su, ba, vs, vb = (np.zeros((T, N), bool) for _ in range(4)); mx = np.zeros((T, N))
    with np.errstate(all="ignore"):
        for k in range(1, HP + 1):
            d = np.full((T, N), np.nan); d[:-k] = (lc[k:] - lc[:-k]) / u[:-k]; mx = np.fmax(mx, np.abs(d))
            su |= (d >= 1.5) & ~vs; vs |= d <= -.5; ba |= (d <= -1.5) & ~vb; vb |= d >= .5
    ok = np.isfinite(u) & np.isfinite(C) & (u > 0); ok[-HP:] = False
    return {k: np.where(ok, v.astype(float), np.nan) for k, v in zip(ETAPAS, (su, ba, mx <= .8))}


def pistas(P, spy):
    H, L, C, V = (P[k] for k in "HLCV"); u = unidad(C); s1 = u / HP ** .5; lc = np.log(C); ls = np.log(spy)[:, None]
    em = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
    with np.errstate(all="ignore"):
        ret = lambda n: (lc - atras(lc, n)) / (s1 * n ** .5); e20, e50, e200 = em(20), em(50), em(200); pc = atras(C, 1); tr = (np.fmax(H, pc) - np.fmin(L, pc)) / C
        d = C - pc; ew = lambda x: pd.DataFrame(x).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().to_numpy(); rsi = 100 - 100 / (1 + ew(np.maximum(d, 0)) / np.maximum(ew(np.maximum(-d, 0)), 1e-12))
        rango = lambda n: np.log(rol(H, n, "max") / rol(L, n, "min")); q = np.where(H > L, (2 * C - H - L) / np.where(H > L, H - L, 1), 0)
        fr = lambda n: (lc - atras(lc, n) - (ls - atras(ls, n))) / (s1 * n ** .5); sub = np.where(d > 0, V, 0.); arr = np.where(np.isfinite(e200), (C > e200).astype(float), np.nan)
        m = np.repeat(np.nanmean(arr, axis=1)[:, None], C.shape[1], 1); sm = (ls - atras(ls, 60)); sm = np.repeat(sm, C.shape[1], 1)
        vm = lambda n: rol(V, n, "mean")
        return {"suba de 5 ruedas": ret(5), "suba de 20 ruedas": ret(20), "suba de 60 ruedas": ret(60), "suba de 120 ruedas": ret(120), "suba de 250 ruedas": ret(250),
                "distancia a la media de 20": np.log(C / e20) / u, "distancia a la media de 50": np.log(C / e50) / u, "distancia a la media de 200": np.log(C / e200) / u,
                "pendiente de la media de 50": np.log(e50 / atras(e50, 20)) / u, "pendiente de la media de 200": np.log(e200 / atras(e200, 20)) / u,
                "distancia al máximo del año": np.log(C / rol(H, 250, "max")) / u, "distancia al mínimo del año": np.log(C / rol(L, 250, "min")) / u, "lugar en el rango de 60": (C - rol(L, 60, "min")) / (rol(H, 60, "max") - rol(L, 60, "min")),
                "RSI": rsi, "ancho del rango de 20 contra el de 120": rango(20) / rango(120), "ancho del rango de 60 contra el de 250": rango(60) / rango(250), "nervios de 10 contra 60": rol(tr, 10, "mean") / rol(tr, 60, "mean"),
                "nervios de 60 contra 250": rol(tr, 60, "mean") / rol(tr, 250, "mean"), "volumen de 5 contra 60": vm(5) / vm(60), "volumen de 20 contra 120": vm(20) / vm(120), "volumen en los días de suba": rol(sub, 20, "sum") / rol(V, 20, "sum"),
                "flujo de dinero de 20": rol(q * V, 20, "sum") / rol(V, 20, "sum"), "fuerza contra el SPY en 20": fr(20), "fuerza contra el SPY en 120": fr(120), "papeles arriba de su media de 200": m, "SPY en 60 ruedas": sm}


def elegir(P, tks, cal, spy, escuela):
    """Aprende siempre con la misma escuela y puntúa la última rueda. -> ({etapa: elegidos}, grupo, casos, {ticker: chance de suba}, del que más tiene al que menos)"""
    F = pistas(P, spy); E = etapas(P["C"]); fe = np.array(cal); X = np.stack(list(F.values()), 2).astype(np.float32); ok = np.isfinite(X).all(2)
    m = ok & np.isfinite(E["suba"]) & ((fe >= "2003") & (fe < "2018-12") & (np.arange(len(fe)) % 5 == 0))[:, None] & np.isin(tks, escuela)[None]
    vivo = ok[-1] & (rol((P["V"] > 0).astype(float), 20, "sum")[-1] >= 15); o = np.flatnonzero(vivo)
    if len(o) < 100 or m.sum() < 50000: raise RuntimeError(f"pocos datos: {len(o)} papeles, {int(m.sum())} casos")
    out, orden = {}, {}
    for e in ("suba", "meseta"):
        mod = HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, random_state=1).fit(X[m], E[e][m])
        p = mod.predict_proba(X[-1, o])[:, 1]; i = np.argsort(-p, kind="stable"); out[e] = [tks[j] for j in o[i][: len(o) // 10]]; orden = {tks[o[k]]: float(p[k]) for k in i} if e == "suba" else orden
    return out, sorted(tks[j] for j in o), int(m.sum()), orden


def acierto(c, cal, tks, E, etapa):
    """De una anotación terminada: % de los elegidos y del grupo que entraron en la etapa. None si todavía no se sabe."""
    if c["fecha"] not in cal: return None
    i = cal.index(c["fecha"]); v = {t: E[etapa][i, tks.index(t)] for t in c["grupo"] if t in tks}; v = {t: x for t, x in v.items() if x == x}; el = [v[t] for t in c[etapa] if t in v]
    return None if not el or i + HP >= len(cal) else {"fecha": c["fecha"], "elegidos_pct": round(100 * sum(el) / len(el), 1), "grupo_pct": round(100 * sum(v.values()) / len(v), 1)}


def anotar(carpeta, fecha, el, grupo, casos):
    """Una por semana. Si ya hay una de esta semana, no se toca (así no se puede elegir después de ver el resultado)."""
    d = Path(carpeta) / "anotaciones"; d.mkdir(parents=True, exist_ok=True); sem = "%d-%02d" % date.fromisoformat(fecha).isocalendar()[:2]
    if any(json.loads(p.read_text(encoding="utf-8"))["semana"] == sem for p in d.glob("*.json")): return False
    (d / f"{fecha}.json").write_text(json.dumps({"fecha": fecha, "semana": sem, "anotado": ahora().isoformat(timespec="minutes"), "version": VERSION, **el, "grupo": grupo, "casos": casos}, ensure_ascii=False), encoding="utf-8")
    return True


def main(carpeta, solo_puestos=False):
    carpeta = Path(carpeta); hoy = ahora().date(); s, cal = S.datos("cedears", hoy)
    if not cal or (hoy - date.fromisoformat(cal[-1])).days > 6: raise SystemExit(f"datos viejos: {cal[-1] if cal else 'nada'}")
    P, tks = S.panel(s, cal); ind = {x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "max")}; spy = np.array([ind[f] for f in cal], float)
    esc = json.loads(CONFIG.read_text(encoding="utf-8"))["escuela"]; el, gr, casos, chance = elegir(P, tks, cal, spy, esc); orden = list(chance); extra = {}
    try:
        o2 = D2.orden(P, tks, cal, spy, esc, pistas, chance); extra = {"version_2": D2.VERSION_2, "orden_2": o2}; el["juntas"] = o2[: len(o2) // 10]
    except Exception as ex: print("ERROR Dabul 2:", type(ex).__name__, str(ex)[:150])  # el desempate sigue con la v1
    carpeta.mkdir(parents=True, exist_ok=True); (carpeta / "puestos.json").write_text(json.dumps({"fecha": cal[-1], "version": VERSION, "orden": orden, **extra}, ensure_ascii=False), encoding="utf-8")
    if solo_puestos: print("puestos hasta", cal[-1], len(orden), orden[:5], "juntas", extra.get("orden_2", [])[:5]); return
    nueva = anotar(carpeta, cal[-1], el, gr, casos)
    co = [c for p in sorted((carpeta / "anotaciones").glob("*.json")) if (c := json.loads(p.read_text(encoding="utf-8")))["version"] == VERSION]; E = etapas(P["C"])
    ac = {e: [a for c in co if (a := acierto(c, cal, tks, E, e))] for e in ("suba", "meseta")}; nan = lambda M: {t: [None if x != x else float(x) for x in M[:, j]] for j, t in enumerate(tks)}; O, C = nan(P["O"]), nan(P["C"])
    pj = [m for c in co if c.get("juntas") and (m := AP.medir({**c, "elegidos": c["juntas"]}, cal, O, C))]; pl = [{**c, "elegidos": c["suba"]} for c in co]; ms = [m for c in pl if (m := AP.medir(c, cal, O, C))]; se = AP.semanas(pl, cal, C); sf = AP.semaforo(se); u = co[-1]
    (carpeta / "informe.json").write_text(json.dumps({"actualizado": ahora().isoformat(timespec="minutes"), "version": VERSION, "ultima": {k: u[k] for k in ("fecha", "suba", "meseta")}, "nueva": nueva, "anotaciones": len(co), "acierto": ac, "plata": ms, "plata_juntas": pj, "semanas": se, "semaforo": sf}, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# La Teoría Dabul v1, en sombra ({hoy:%d/%m/%Y})", "", "No son recomendaciones: con la historia no alcanzó para pagar la comisión.", "", f"Última anotación: {u['fecha']}, entre {len(u['grupo'])} CEDEARs.", "",
          f"- Más chance de suba fuerte: {', '.join(u['suba'])}", f"- Más chance de meseta: {', '.join(u['meseta'])}", "", f"Plata de los de suba contra el grupo: {sf['texto']}.", "", "| Anotación | Ruedas | Elegidos % | Grupo % | Neto % |", "|---|---|---|---|---|"]
    md += [f"| {m['fecha']} | {m['ruedas']}{' ✔' if m['cerrada'] else ''} | {m['elegidos']} | {m['grupo']} | {m['neto']} |" for m in ms[-20:]] + ["", "Aciertos (anotaciones con 60 ruedas cumplidas)", "", "| Etapa | Anotación | Elegidos % | Grupo % |", "|---|---|---|---|"]
    md += [f"| {e} | {a['fecha']} | {a['elegidos_pct']} | {a['grupo_pct']} |" for e in ac for a in ac[e][-20:]] + [""]
    (carpeta / "INFORME.md").write_text("\n".join(md), encoding="utf-8"); print("hasta", cal[-1], "grupo", len(gr), "casos", casos, "nueva", nueva, el)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["puestos"])
