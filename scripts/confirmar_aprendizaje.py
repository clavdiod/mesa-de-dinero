"""28/12/2026: confirmación de la pista de probar_aprendizaje.py (arboles a 60 ruedas pasó en los dos exámenes, pero era informativo). NO mezclar en main.

Definido ANTES de mirar; mismo modelo, mismos datos de entrada y mismo costo, sin tocar nada. Solo 60 ruedas.
Examen NUEVO: empresas del S&P 400 (medianas) que no son CEDEAR ni S&P 500, desde 2008. Nunca se usaron en estas pruebas.
Controles, para saber de dónde sale la ventaja:
  misma_vol: cada elegido contra los 10 no elegidos de volatilidad (60 ruedas) más parecida ese día. Si acá desaparece, solo compraba papeles más movidos.
  sin_caidos: se sacan, de los elegidos y del grupo, los papeles a más de 30% de su máximo de 12 meses (ahí pesa más que falten los que quebraron).
  cinco: solo los 5 mejores (lo que se puede comprar de verdad). Informa.
Vara: en NUEVO, neto de costo, rango 99% por semestres arriba de cero en el principal, en misma_vol y en sin_caidos. Se informa lo mismo en los otros dos grupos.
"""
import csv, io, json, os, re, sys, time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_aprendizaje as M
import probar_permutacion as PP

r2, H = M.r2, 60


def control(S, F, vol, dias, sem, R, modo):
    antes, x, g, ab = {}, [], [], []
    for t in dias:
        o = np.flatnonzero(np.isfinite(S[t]) & np.isfinite(F[t]) & np.isfinite(vol[t]))
        if len(o) < 15: continue
        k = 5 if modo == "cinco" else max(3, len(o) // 10); q = o[np.argsort(-S[t, o])[:k]]; antes[t] = set(q); p = antes.get(t - H); c = 1.0 if p is None else len(antes[t] - p) / k
        if modo == "misma_vol":
            z = np.setdiff1d(o, q); ref = np.mean([F[t, z[np.argsort(np.abs(vol[t, z] - vol[t, a]))[:10]]].mean() for a in q])
        else: ref = F[t, o].mean()
        x.append(F[t, q].mean() - ref - M.COSTO * c); g.append(sem[t]); ab.append((np.median(F[t, q]) - np.median(F[t, o])))
    x, g = np.array(x), np.array(g); q = M.rango(x, g, R); por = [x[g == s].mean() for s in np.unique(g)]
    return {"fechas": len(x), "semestres": len(por), "a_favor": int(sum(v > 0 for v in por)), "neto": r2(x.mean()), "rango99": q, "dif_medianas_bruta": r2(np.mean(ab)), "primera_mitad": r2(x[:len(x) // 2].mean()), "segunda_mitad": r2(x[len(x) // 2:].mean()),
            "sin_mejor_semestre": r2(x[g != np.unique(g)[int(np.argmax(por))]].mean()), "pasa": bool(q[0] > 0)}


def medir(nom, P, fe, desde):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); an = [f[:4] for f in fe]
    i0 = max(np.searchsorted(fe, desde), 260); ini = [i0] + [i for i in range(i0 + 1, T) if an[i] != an[i - 1]] + [T]; dias = np.arange(260, T, M.PASO); ex = dias[dias >= i0]
    with np.errstate(all="ignore"): f, d, mk = M.rasgos(P)
    vivo = np.isfinite(PP.futuro(P, 1)); X = np.stack([np.where(vivo, M.puesto(np.where(vivo, np.where(np.isfinite(x), x, np.nan), np.nan)), np.nan) for x in f.values()] + [np.repeat(m[:, None], N, 1) for m in mk], 2).astype(np.float32)
    F = PP.futuro(P, H); Y = M.puesto(F); S = M.entrenar_y_puntuar(X, Y, dias, H, M.arboles, ini); vol = f["vol60"]; arriba = f["max250"] > np.log(.7); v = {}
    print("@@", nom, json.dumps({"papeles": N, "desde": fe[i0], "hasta": fe[-1], "caidos_pct_del_grupo": r2((~arriba[ex])[np.isfinite(S[ex])].mean() * 100)}), flush=True)
    for modo, s in (("principal", S), ("misma_vol", S), ("sin_caidos", np.where(arriba, S, np.nan)), ("cinco", S)):
        o = control(s, F, vol, ex, sem, R, modo); v[modo] = o["pasa"]; print("@@", nom, json.dumps({"control": modo, **o}), flush=True)
    q = [np.flatnonzero(np.isfinite(S[t])) for t in ex]; K = {k: [] for k in f}
    for t, o in zip(ex, q):
        if len(o) >= 15:
            b = o[np.argsort(-S[t, o])[:max(3, len(o) // 10)]]
            for n, k in enumerate(f): K[k].append(np.nanmean(X[t, b, n]))
    print("@@", nom, "qué elige (puesto medio, 0,5 = como el grupo)", json.dumps({k: r2(np.mean(z)) for k, z in K.items()}), flush=True)
    return v


def main():
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; sp = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}
    ht = gratis._S.get("https://en.wikipedia.org/wiki/List_of_S%26P_400_companies", timeout=30, headers={"User-Agent": "Mozilla/5.0 (prueba academica)"}).text
    tb = ht[ht.find('id="constituents"'):]; med = sorted({m for f in tb.split("<tr")[1:480] if (m := next(iter(re.findall(r'>([A-Z]{1,5}(?:\.[A-Z])?)</a>', f)), None))} - set(ced) - sp); print("@@ medianas", len(med), flush=True)
    if len(med) < 250: raise SystemExit("no salió la lista del S&P 400")
    P, _ = PP.panel(lim(A.bajar(med, "max")), spy); v = medir("NUEVO_MEDIANAS", P, spy, "2008-01-01"); print("@@ VARA", json.dumps(v), "CONFIRMA" if all(v[k] for k in ("principal", "misma_vol", "sin_caidos")) else "NO CONFIRMA", flush=True)
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_visto", P, spy, "2016-12-27")
    P, _ = PP.panel(lim(A.bajar(sorted(sp - set(ced) - {"BRK.B", "GOOG"}), "max")), spy); medir("SP_visto", P, spy, "2008-01-01")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
