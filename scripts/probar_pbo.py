"""29/12/2026 (Clau, por un tweet que nombraba pypbo): ¿elegir «la mejor regla» mirando el pasado sirve o engaña?
SOLO PRUEBA, fuentes públicas (Yahoo, data912, SEC, lista del S&P 500): sin IOL, sin IA, sin la base. NO mezclar en main. Definido ANTES de mirar.
Exámenes: CEDEARs (10 años) y S&P 500 fuera de CEDEARs (desde 2002). Argentinas (dólares CCL): solo informan, pocos episodios.
La cuenta es la de Bailey, Borwein, López de Prado y Zhu (CSCV), escrita acá; no se instala código de terceros.

1 PBO. MENU = lo que hoy puede originar compras en CEDEARs y se puede rehacer: Cazador (4 estrategias) y Wall Street, a 20 y 60 ruedas (10 opciones).
  Cada opción es una serie diaria: papeles abiertos en partes iguales, tope 25%, menos el promedio del grupo ese día, con 1,2% de costo.
  Los años se cortan en 16 tramos; en cada una de las 12.870 formas de repartirlos en dos mitades se elige la mejor por Sharpe en una y se la mira en la otra.
  PBO = de cada 100 repartos, en cuántos la elegida queda en la mitad de abajo en la otra mitad.
  PIERDE = de cada 100, en cuántos la elegida pierde contra el grupo en la otra mitad.
  Vara: elegir sirve si PBO <= 20 y PIERDE <= 20 en los DOS exámenes.
  Informa: AMPLIO = las 6 reglas (se suma pánico) a 10, 20, 40 y 60 ruedas (24 opciones); y MENU sin costos.
  Calibración: 200 mundos inventados con la misma relación entre opciones y ventaja cero, y otros 200 donde una sola tiene Sharpe 1.
2 ELECCION REAL. El Cazador elige solo: mira 5 años, se queda con el plazo que más le ganó al promedio y activa la estrategia si pasa sus filtros
  (52% de aciertos, 40 casos, 60% de los años a favor con 3 años o más, +1 punto). Se repite cada 63 ruedas solo con compras ya cerradas, con los
  mismos filtros, y se miran las señales de las 63 ruedas siguientes, por compra, contra el grupo en las mismas ruedas y con costo.
  Vara: la elección sirve si en los DOS exámenes las activas le ganan (a) al grupo y (b) a las apagadas, con el rango 95% (por semestres) sobre cero.
Límites: solo papeles que hoy existen; sin dividendos, alarmas, filtros ni votos del Comité; la mesa reentrena más seguido que cada 63 ruedas."""
import csv, io, itertools, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_cuatro_controles as CC
import probar_permutacion as PP
from probar_permutacion import atras, unicas

COSTO, TRAMOS, TOPE = 1.2, 16, 4
COMBOS = np.array([[k in c for k in range(TRAMOS)] for c in itertools.combinations(range(TRAMOS), TRAMOS // 2)], float)
r2 = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)
sale = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


def diaria(P, d, j, h, en, costo):
    """Ganancia diaria de la cartera menos la del grupo (en fracción)."""
    C, O = P["C"], P["O"]; T = len(C); suma, n = np.zeros(T), np.zeros(T)
    with np.errstate(all="ignore"):
        R = np.clip(np.nan_to_num(C / atras(C, 1) - 1, posinf=0, neginf=0), -.6, .6); vivo = np.isfinite(C) & np.isfinite(atras(C, 1))
        X = R - (np.where(vivo, R, 0).sum(1) / np.maximum(vivo.sum(1), 1))[:, None]
        E = np.clip(np.nan_to_num(C / O - 1, posinf=0, neginf=0), -.6, .6) if en == "O" else np.zeros_like(C)
        E = E - (np.where(vivo, E, 0).sum(1) / np.maximum(vivo.sum(1), 1))[:, None]
    for x, y in zip(d, j):
        r = X[x + 1:x + h + 1, y].copy(); r[0] = E[x + 1, y]; r[0] -= costo / 200; r[-1] -= costo / 200
        suma[x + 1:x + h + 1] += r; n[x + 1:x + h + 1] += 1
    return suma / np.maximum(n, TOPE)


def cscv(M):
    """M: ruedas x opciones. (PBO, PIERDE, Sharpe anual mediano de la elegida adentro y afuera, qué opción se elige)."""
    T = len(M) // TRAMOS * TRAMOS; B = M[len(M) - T:].reshape(TRAMOS, T // TRAMOS, -1); n = T / 2
    s1, s2 = B.sum(1), (B ** 2).sum(1)
    def sh(c):
        m = c @ s1 / n; v = c @ s2 / n - m * m; return m / np.sqrt(np.maximum(v, 1e-18)) * np.sqrt(252)
    a, b = sh(COMBOS), sh(1 - COMBOS); k = a.argmax(1); f = np.arange(len(a)); fuera = b[f, k]
    w = ((b < fuera[:, None]).sum(1) + .5 * ((b == fuera[:, None]).sum(1) - 1)) / (M.shape[1] - 1)  # 0 = la peor, 1 = la mejor
    return {"pbo": np.mean(np.where(w == .5, .5, w < .5)) * 100, "pierde": np.mean(fuera <= 0) * 100, "adentro": np.median(a[f, k]), "afuera": np.median(fuera), "elige": np.bincount(k, minlength=M.shape[1]) / len(k) * 100}


def pbo(nom, que, S, nombres, calibrar=False):
    r = cscv(S); an = S.mean(0) * 25200; sh = S.mean(0) / np.maximum(S.std(0), 1e-12) * np.sqrt(252); o = np.argsort(-r["elige"])[:4]
    f = {"opciones": len(nombres), "ruedas": len(S), "PBO": r2(r["pbo"], 1), "PIERDE": r2(r["pierde"], 1), "sharpe_elegida_adentro_y_afuera": [r2(r["adentro"]), r2(r["afuera"])], "mas_elegidas_pct": {nombres[k]: r2(r["elige"][k], 0) for k in o}}
    f["pasa"] = bool(r["pbo"] <= 20 and r["pierde"] <= 20); sale(nom, "pbo", que, f)
    sale(nom, "opciones", que, {nombres[k]: [r2(an[k], 1), r2(sh[k])] for k in np.argsort(-sh)})
    if calibrar:
        R = np.random.default_rng(20261229); K = np.cov(S.T); L = np.linalg.cholesky(K + np.eye(len(K)) * np.trace(K) / len(K) * 1e-9); sd = np.sqrt(np.diag(K))
        for w, sr in (("sin ventaja", 0), ("una con Sharpe 1", 1)):
            z = []
            for q in range(200):
                m = np.zeros(len(K)); m[q % len(K)] = sr / np.sqrt(252) * sd[q % len(K)]; c = cscv(R.standard_normal(S.shape) @ L.T + m); z.append((c["pbo"], c["pierde"]))
            z = np.array(z); sale(nom, "calibracion", que, w, {"PBO_mediana_p10_p90": [r2(v, 1) for v in np.percentile(z[:, 0], [50, 10, 90])], "PIERDE_mediana": r2(np.median(z[:, 1]), 1), "pasan_pct": r2(np.mean((z <= 20).all(1)) * 100, 1)})
    return f


def rango(a, sa, b, sb, R, n=4000):
    """Rango 95% de promedio(a) - promedio(b), sorteando semestres enteros (b puede ser None)."""
    s = sorted(set(sa) | set(sb if b is not None else [])); p = {x: i for i, x in enumerate(s)}; N = len(s); w = R.multinomial(N, np.full(N, 1 / N), n).astype(float)
    def me(x, sx):
        q = np.array([p[v] for v in sx]); c, t = np.bincount(q, minlength=N), np.bincount(q, x, N)
        with np.errstate(all="ignore"): return (w @ t) / (w @ c)
    z = me(a, sa) - (me(b, sb) if b is not None else 0); return [r2(v) for v in np.nanpercentile(z, [2.5, 97.5])]


def eleccion(nom, P, fe, reg, en, monto, lo):
    """El reentrenamiento del Cazador, hacia adelante."""
    R = np.random.default_rng(20261229); an = np.array([int(f[:4]) for f in fe]); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); T = len(fe); Fs = {h: CC.futuro(P, h, en, monto) for h in (20, 60)}
    with np.errstate(all="ignore"): G = {h: np.nanmean(F, axis=1) for h, F in Fs.items()}
    ev = {k: unicas(np.where(np.arange(T)[:, None] >= lo, S, False), Fs[60], 21) for k, S in reg.items()}; sel, no, cuenta, plazos = [], [], {k: 0 for k in reg}, {20: 0, 60: 0}; vueltas = 0
    for t in range(lo + 1000, T - 60, 63):  # 1.000 ruedas de compras como mínimo; ventana de 5 años (1.260)
        ini = max(lo, t - 1260); vueltas += 1; base, by = {}, {}
        for h, F in Fs.items():
            Z = F[ini:t - 61]; base[h] = np.nanmean(Z); by[h] = {y: np.nanmean(Z[an[ini:t - 61] == y]) for y in set(an[ini:t - 61])}
        for k, (d, j) in ev.items():
            q = (d >= ini) & (d < t - 61); D = {}
            for h, F in Fs.items():
                x, y = F[d[q], j[q]], an[d[q]]; ok = np.isfinite(x); x, y = x[ok], y[ok]
                if len(x) < 20: continue
                a = [x[y == u].mean() - by[h][u] for u in set(y) if (y == u).sum() >= 5]
                D[h] = (x.mean() - base[h], (x > 0).mean() >= .52 and len(x) >= 40 and len(a) >= 3 and np.mean(np.array(a) > 0) >= .6)
            if not D: continue
            va = [h for h in D if D[h][1]]; h = max(va or D, key=lambda h: D[h][0]); act = h in va and D[h][0] >= 1
            n = (d >= t) & (d < min(t + 63, T - h)); x = Fs[h][d[n], j[n]] - COSTO - G[h][d[n]]; ok = np.isfinite(x)
            (sel if act else no).append((x[ok], sem[d[n]][ok], np.full(ok.sum(), D[h][0])))
            if act: cuenta[k] += 1; plazos[h] += 1
    ju = lambda v: [np.concatenate([z[i] for z in v]) if v else np.array([]) for i in range(3)]
    a, sa, pa = ju(sel); b, sb, _ = ju(no); f = {"vueltas": vueltas, "activa_de_cada_100": {k: r2(v / vueltas * 100, 0) for k, v in cuenta.items()}, "plazo_elegido": plazos, "compras_activas_y_apagadas": [len(a), len(b)]}
    if len(a) < 40 or len(b) < 40: f["pasa"] = False; f["sin"] = "pocas compras"; sale(nom, "eleccion", f); return f
    g = rango(a, sa, None, None, R); d_ = rango(a, sa, b, sb, R)
    f.update({"prometia_contra_el_promedio": r2(pa.mean()), "activas_contra_grupo_neto": [r2(a.mean()), g], "apagadas_contra_grupo_neto": [r2(b.mean()), rango(b, sb, None, None, R)], "activas_menos_apagadas": [r2(a.mean() - b.mean()), d_], "pasa": bool(g[0] > 0 and d_[0] > 0)})
    sale(nom, "eleccion", f); return f


def series(P, reg, plazos, en, monto, lo, costo=COSTO):
    nombres, col = [], []
    for k, S in reg.items():
        for h in plazos:
            F = CC.futuro(P, h, en, monto); S_ = S.copy(); S_[:lo] = False; d, j = unicas(S_, F, h)
            if len(d) < 40: continue
            nombres.append(f"{k}_{h}"); col.append(diaria(P, d, j, h, en, costo)[lo + 1:])
    return np.array(col).T, nombres


def correr(nom, P, fe, reg, en="O", monto=0.0, lo=CC.INI):
    menu = {k: v for k, v in reg.items() if k != "panico"} if nom != "ARGENTINAS" else reg
    a = pbo(nom, "MENU", *series(P, menu, (20, 60), en, monto, lo), calibrar=True); pbo(nom, "MENU sin costos", *series(P, menu, (20, 60), en, monto, lo, 0.0)); pbo(nom, "AMPLIO", *series(P, reg, (10, 20, 40, 60), en, monto, lo))
    return a, None if nom == "ARGENTINAS" else eleccion(nom, P, fe, {k: v for k, v in reg.items() if k.startswith("cazador")}, en, monto, lo)


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    def reglas(P, fe, r):
        lados = [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
        return {**{k: S for k, (S, h) in CC.reglas_cazador(P).items()}, "wallstreet": CC.regla_wallstreet(P, *lados), "panico": PP.s_panico(P)}
    ced = PP.universo("cedears"); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(bajar(ced, "10y"), fe); sale("CEDEARS papeles", len(tks), "ruedas", len(fe), fe[0], fe[-1])
    a = correr("CEDEARS", P, fe, reglas(P, fe, "10y"))
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, tks = PP.panel({t: w for t, v in bajar(otras, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe); sale("SP500 papeles", len(tks), "ruedas", len(fe), fe[0], fe[-1])
    b = correr("SP500", P, fe, reglas(P, fe, "max"))
    sale("VARA", {"1_PBO": [a[0]["pasa"], b[0]["pasa"]], "2_ELECCION": [a[1]["pasa"], b[1]["pasa"]]})
    acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10); cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe); sale("ARGENTINAS papeles", len(tks), "ruedas", len(fe))
    correr("ARGENTINAS", P, fe, {"rebote": PP.s_rebote(P), "panico": PP.s_panico(P), "anticipador_arg": CC.anticipador_arg(acc, merv, rp, ccl, fe, tks)}, "C", 1e5, 750)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
