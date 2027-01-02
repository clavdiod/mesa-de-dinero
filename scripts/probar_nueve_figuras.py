"""2/1/2027 (Clau, tweet de @hb_stocks "las 9 mejores figuras de swing para 2027", sobre las 30 que más subieron en India). SOLO PRUEBA. NO mezclar en main.
Solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa.
El tweet cuenta solo ganadoras: no dice cuántas hicieron la figura y no subieron. Acá se mira al revés, todas las veces que apareció.
Ya probadas y no se repiten: VCP, base semanal (parecida a la plana y a la clásica) y multibagger. La de empresas recién listadas no se prueba: muy pocos casos en CEDEARs.

Definido ANTES de mirar resultados; no se ajusta. Los números son de las láminas; entre corchetes, los que faltaban. Semanas completas, se decide con el cierre.
  SALTO: semana de +15% o más con 5 veces el volumen de las 10 anteriores; sale de una base [12 semanas con 30% o menos de profundidad] y cierra arriba de ella; la semana siguiente
    cierra arriba de la base. Recién ahí se compra. (El motivo, resultados o contrato, no se puede medir.)
  LARGA: 18 semanas o más [hasta 51] sin superar un techo, menos de 40% de profundidad; media de 40 semanas chata en la base [cambia 15% o menos] y subiendo [contra 4 semanas antes];
    volumen de la segunda mitad menor que el de la primera; cierra la semana arriba del techo; le gana al grupo [en 4 semanas].
  PROFUNDA: techo de hace 20 a [65] semanas, caída de 30 a 40%; recuperación sin saltos [ninguna semana de +15%]; pausa angosta [últimas 3 semanas: 12% de alto o menos y cierres a 12% del
    techo]; desde el piso le gana al grupo; cierra arriba del techo.
  TAZA: caída de 15 a 35% desde el techo izquierdo [7 a 65 semanas]; redonda, no en V [4 cierres o más en el tercio de abajo]; la derecha llega a 10% o menos del techo; asa de 1 a 4
    semanas, menor a 12% y con volumen debajo del promedio de 10 semanas; cierra arriba del asa.
  TRESQ (diaria): suba de 40% o más [en 40 ruedas]; descanso [5 a 40 ruedas] menor a 25%, sin día de baja fuerte [-8%] ni rechazo con volumen [baja con 2 veces el promedio], sin cerrar
    [más de 3%] debajo de la EMA20; cierra arriba del techo, en el cuarto de arriba del día y con 1,5 veces el volumen.
Se compra en la apertura siguiente (argentinas, al cierre siguiente). 1,2% ida y vuelta. Un caso por papel cada 60 ruedas.
VARA, por figura: a 60 ruedas, neto, contra el promedio del grupo en las mismas ruedas, rango 99% (son cinco figuras) por semestres sobre cero, y también positivo en el 30% final, en los
  DOS exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002. Con menos de 100 casos en uno, no se decide.
Informan: 20 y 120 ruedas; contra papeles igual de nerviosos (mismo quinto de volatilidad); alarmas de hoy de la mesa; cuántas suben 50% y 100% en 120 ruedas contra igual de nerviosos;
  de las subas de 100%, cuántas tuvieron la figura; SALTO sin esperar la semana y cuántos ya los veía el gap del Cazador; S&P 400, CEDEARs 2002-2016 y argentinas.
Testigos: "tramposa" (mira el futuro) tiene que pasar; el mercado inventado (--inventado) no. Límite: solo papeles que hoy existen (favorece a las figuras)."""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import alarmas, lista

COM, r2, FIG = 1.2, A.r2, ("SALTO", "LARGA", "PROFUNDA", "TAZA", "TRESQ")
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def semanal(H, L, C, V, I, G):
    """Un papel en semanas; I = índice del grupo (log). Devuelve {figura: [semana de la compra]}."""
    out = {k: [] for k in ("SALTO", "LARGA", "PROFUNDA", "TAZA", "SALTO sin esperar")}; T = len(C); m40 = pd.Series(C).rolling(40).mean().to_numpy()
    for s in range(70, T):
        if not np.isfinite(C[s - 70:s + 1]).all() or not (V[s - 12:s + 1] > 0).all(): continue
        # salto
        te, pi = H[s - 12:s].max(), L[s - 12:s].min()
        if C[s] >= 1.15 * C[s - 1] and V[s] >= 5 * V[s - 10:s].mean() and pi >= .70 * te and C[s] > te:
            out["SALTO sin esperar"].append(s)
            if s + 1 < T and C[s + 1] > te: out["SALTO"].append(s + 1)
        # bases con techo: última vez del máximo de las 65 semanas previas
        for k, n0, n1 in (("LARGA", 18, 51), ("PROFUNDA", 20, 65)):
            h = H[s - n1 - 1:s]; n = len(h) - 1 - (len(h) - 1 - int(np.argmax(h[::-1]))) + 1; te = h.max()  # n = semanas desde el techo
            if not (n0 <= n <= n1 and C[s] > te): continue
            b = slice(s - n + 1, s); piso = L[b].min(); prof = 1 - piso / te
            if k == "LARGA":
                mit = (s - n + 1 + s) // 2
                if prof < .40 and abs(m40[s] / m40[s - n] - 1) <= .15 and m40[s] > m40[s - 4] and V[mit:s].mean() < V[s - n + 1:mit].mean() and np.log(C[s] / C[s - 4]) > I[s] - I[s - 4]: out[k].append(s)
            elif .30 <= prof <= .40:
                p = s - n + 1 + int(np.argmin(L[b]))
                if p < s - 3 and (C[p + 1:s] / C[p:s - 1]).max() < 1.15 and H[s - 3:s].max() / L[s - 3:s].min() <= 1.12 and C[s - 3:s].min() >= .88 * te and np.log(C[s] / C[p]) > I[s] - I[p]: out[k].append(s)
        # taza con asa: r = semana del techo derecho; asa = r+1 .. s-1
        for a in (1, 2, 3, 4):
            r = s - a - 1; asa = slice(r + 1, s)
            if not (C[s] > H[r] and H[asa].max() <= H[r] and L[asa].min() > .88 * H[r] and V[asa].mean() < V[r - 9:r + 1].mean()): continue
            izq = H[r - 65:r - 6]; i = r - 65 + len(izq) - 1 - int(np.argmax(izq[::-1])); te = H[i]; q = slice(i + 1, r)
            if H[q].max() >= te or H[r] < .90 * te or H[r] > 1.05 * te: continue
            piso = L[q].min(); prof = 1 - piso / te
            if .15 <= prof <= .35 and (C[q] <= piso + (te - piso) / 3).sum() >= 4: out["TAZA"].append(s); break
    return out


def senales(P, fe):
    O, H, L, C, V = (P[k] for k in "OHLCV"); T, N = C.shape; d = pd.to_datetime(pd.Series(fe)); w = (d - pd.to_timedelta(d.dt.weekday, unit="D")).to_numpy(); ini = np.flatnonzero(np.r_[True, w[1:] != w[:-1]]); fin = np.r_[ini[1:], T] - 1
    with np.errstate(all="ignore"):
        I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
        WH, WL, WC, WV = np.fmax.reduceat(H, ini), np.fmin.reduceat(L, ini), C[fin], np.add.reduceat(np.nan_to_num(V), ini)
        S = {k: np.zeros(C.shape, bool) for k in (*FIG, "SALTO sin esperar")}
        for j in range(N):
            for k, v in semanal(WH[:, j], WL[:, j], WC[:, j], WV[:, j], I[fin], None).items(): S[k][fin[v], j] = True
        e20 = pd.DataFrame(C).ewm(span=20, adjust=False, min_periods=20).mean().to_numpy(); v50 = atras(rol(V, 50, "mean"), 1); ret = C / atras(C, 1) - 1
        malo = ((ret <= -.08) | ((ret < 0) & (V >= 2 * v50)) | (C < .97 * e20)).astype(float); rom = (V >= 1.5 * v50) & ((C - L) >= .75 * (H - L)); x = np.zeros(C.shape, bool)
        for n in range(5, 41):  # n ruedas de descanso después del techo
            te = atras(H, n + 1); x |= rom & (C > te) & (atras(rol(H, n, "max"), 1) <= te) & (te >= atras(rol(H, 40, "max"), n + 1)) & (te / atras(rol(L, 40, "min"), n + 1) >= 1.4) & (atras(rol(L, n, "min"), 1) > .75 * te) & (atras(rol(malo, n, "sum"), 1) == 0)
        S["TRESQ"] = x
    return S, I


def rango(x, sem, R, p=99, n=4000):
    u, inv = np.unique(sem, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (n, len(u))); q = (100 - p) / 2
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [q, 100 - q])]


def medir(nom, P, fe, desde="0", hasta="9", tks=None):
    S, I = senales(P, fe); C = P["C"]; T, N = C.shape; R = np.random.default_rng(20270102); a, z = max(360, int(np.searchsorted(fe, desde))), min(T - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}
    F = {h: PP.futuro(P, h) for h in (20, 60, 120)}; en = P[PP.OPC["entrada"]]; gap = PP.s_gap(P) if PP.OPC["entrada"] == "O" else np.zeros(C.shape, bool)
    with np.errstate(all="ignore"):
        vo = rol(np.log(C / atras(C, 1)), 60, "std"); qv = np.ceil(pd.DataFrame(np.where(np.isfinite(F[20]), vo, np.nan)).rank(axis=1, pct=True).to_numpy() * 5); G = {h: np.nanmean(F[h], axis=1) for h in F}
        mx = np.full((T, N), np.nan); mx[:T - 121] = np.lib.stride_tricks.sliding_window_view(C, 120, axis=0)[1:T - 120].max(-1)[: T - 121] / en[1:T - 120] - 1
        mx = np.where(np.isfinite(F[120]), mx, np.nan); gv = {h: np.full((T, N), np.nan) for h in F}; pv = {u: np.full((T, N), np.nan) for u in (.5, 1)}
        for q in range(1, 6):
            m = qv == q
            for h in F: v = np.nanmean(np.where(m, F[h], np.nan), axis=1); gv[h] = np.where(m, v[:, None], gv[h])
            for u in pv: v = np.nanmean(np.where(m & np.isfinite(mx), mx >= u, np.nan), axis=1); pv[u] = np.where(m, v[:, None], pv[u])
    S["tramposa"] = (F[60] - G[60][:, None] > 0) & (np.arange(T)[:, None] % 5 == 0); dice(nom, {"papeles": N, "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z], "normal_60": r2(np.nanmean(F[60][a:z]))})
    for k, s0 in S.items():
        s = s0.copy(); s[:a] = False; s[z:] = False; f = {"figura": k}
        for h in (60, 20, 120):
            d, j = PP.unicas(s, F[h], 60)
            if len(d) < 20: f[h] = {"pocos": len(d)}; continue
            y = F[h][d, j] - COM; g = y - G[h][d]; v = y - gv[h][d, j]; ok = np.isfinite(v); fi = d >= corte
            f[h] = {"n": len(d), "neto": r2(y.mean()), "mediana": r2(np.median(y)), "ganan": r2((y > 0).mean() * 100), "contra_grupo": r2(g.mean()), "rango99": rango(g, sem[d], R), "rango95": rango(g, sem[d], R, 95),
                    "final": [int(fi.sum()), r2(g[fi].mean()) if fi.any() else None], "igual_de_nerviosos": [r2(v[ok].mean()), rango(v[ok], sem[d][ok], R)], "sin_5pct_mejores": r2(np.sort(g)[: -max(1, len(g) // 20)].mean()), "peor5pct": r2(A.peor(y))}
        d, j = PP.unicas(s, F[120], 60); ok = np.isfinite(mx[d, j]) & np.isfinite(pv[1][d, j]); d, j = d[ok], j[ok]
        if len(d) >= 20: f["suben_en_120"] = {f"{int(u * 100)}%": [r2((mx[d, j] >= u).mean() * 100), r2(pv[u][d, j].mean() * 100)] for u in pv}
        if k in FIG:
            d, j = PP.unicas(s, F[60], 60)
            if len(d) >= 20: x, e = alarmas(P, d, j); g = x - (np.exp(I[np.minimum(e, T - 1)] - I[d]) - 1) * 100; f["con_alarmas_de_hoy"] = {"neto": r2(x.mean()), "ganan": r2((x > 0).mean() * 100), "contra_grupo": [r2(g.mean()), rango(g, sem[d], R)]}
            if k == "SALTO" and len(d): f["ya_lo_vio_el_gap_pct"] = r2(np.mean([gap[max(0, t - 10):t + 1, c].any() for t, c in zip(d, j)]) * 100)
        q = f[60]; f["pasa"] = bool(q.get("n", 0) >= 100 and q["rango99"][0] > 0 and (q["final"][1] or 0) > 0); f["alcanzan_los_casos"] = q.get("n", 0) >= 100; res[k] = f; dice(nom, f)
    n, c = 0, dict.fromkeys(FIG, 0); alguna = 0
    for j in range(N):
        u = -999
        for t in np.flatnonzero(mx[:, j] >= 1):
            if a <= t < z and t - u >= 120:
                u = t; n += 1; v = [S[k][max(0, t - 5):t + 41, j].any() for k in FIG]; alguna += any(v)
                for k, b in zip(FIG, v): c[k] += bool(b)
    dice(nom, {"subas_de_100_en_120_ruedas": n, "tuvieron_la_figura_cerca_del_arranque": c, "alguna_de_las_cinco": alguna}); res["S"] = S; return res


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2001"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2001"]) > 420}, spy)
    P, tk = pan(ced); medir("CEDEARS_2002_2016", P, spy, hasta="2016-07"); c = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    dice("ULTIMAS 5 RUEDAS CEDEARS", {k: sorted([tk[j], spy[t]] for t, j in zip(*np.nonzero(c["S"][k])) if t >= len(spy) - 5) for k in FIG}); c.pop("S")
    s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"})[0], spy); s.pop("S"); m = medir("SP400", pan(set(g4) - set(g5) - set(ced))[0], spy); m.pop("S")
    print("@@ VARA [CEDEARs, S&P 500, S&P 400 informa]", {k: [x[k]["pasa"] for x in (c, s, m)] for k in c}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


def inventado():
    R = np.random.default_rng(2); T, N = 5500, 200; m = R.normal(.0004, .011, (T, 1)); C = 50 * np.exp((m + R.normal(0, 1, (T, N)) * np.linspace(.01, .03, N)).cumsum(0)); O = np.vstack([C[:1], C[:-1]]); v = np.exp(R.normal(0, .8, (T, N)))
    medir("INVENTADO", {"O": O, "H": np.maximum(O, C) * 1.003, "L": np.minimum(O, C) * .997, "C": C, "V": v}, [str(x)[:10] for x in pd.bdate_range("2003-01-01", periods=T)])


def dibujos():
    """Cada figura dibujada a mano tiene que detectarse, y un papel sin figura no."""
    def sem(c, v): c = np.array(c, float); return c * 1.005, c * .995, c, np.array(v, float), np.zeros(len(c)), None
    pre = list(np.linspace(60, 100, 50)); rs = {}
    q = [90] * 75 + [92, 110, 111]; rs["SALTO"] = semanal(*sem(q, [10] * 76 + [60, 20]))
    q = [92 - 6 * (i % 2) for i in range(60)] + [104] + list(93 + 4 * np.sin(np.arange(25))) + [106]; rs["LARGA"] = semanal(*sem(q, [20] * 73 + [10] * 13 + [30]))
    q = pre + [100] + list(np.linspace(97, 66, 12)) + list(np.linspace(68, 96, 14)) + [96, 97, 96, 104]; rs["PROFUNDA"] = semanal(*sem(q, [10] * len(q)))
    q = pre + [100] + list(np.linspace(97, 80, 6)) + [78, 77, 77, 78, 79] + list(np.linspace(82, 98, 7)) + [99, 95, 94, 103]; rs["TAZA"] = semanal(*sem(q, [10] * (len(q) - 3) + [5, 5, 20]))
    print({k: (k, v[k], "total", len(q)) for k, v in rs.items()}); print("liso", semanal(*sem([100] * 120, [10] * 120)))
    assert all(v[k] for k, v in rs.items())
    c = np.r_[np.full(300, 50.), np.linspace(50, 75, 30), np.full(12, 72.), 78, np.full(200, 78.)]; C = np.c_[c, np.full(len(c), 50.)]; V = np.full(C.shape, 10.); V[342] = 30
    S, _ = senales({"O": C, "H": C * 1.002, "L": C * .998, "C": C, "V": V} | {"L": np.where(np.arange(len(c))[:, None] == 342, C * .97, C * .998)}, [str(x)[:10] for x in pd.bdate_range("2020-01-01", periods=len(c))]); print("TRESQ", np.argwhere(S["TRESQ"])); assert S["TRESQ"][342, 0] and S["TRESQ"].sum() == 1


if __name__ == "__main__":
    t0 = time.time(); dibujos() if "--dibujos" in sys.argv else inventado() if "--inventado" in sys.argv else main(); print("segundos", round(time.time() - t0))
