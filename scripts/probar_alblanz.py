"""28/12/2026 (por un tweet en chino, pedido de Clau: "probá todo con la historia"): los 15 indicadores gratis de alblanz para TradingView.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar; no se ajusta. Reglas del autor (github.com/AlblanzA/alblanztrading-indicators) con SUS valores normales, reescritas de cero.
Velas diarias (_D) y semanales (_S). Señal al cierre; compra al día siguiente (EE.UU. apertura, argentinas cierre). Costo 1,2%.
Plazo que decide: 20 ruedas en diarias, 60 en semanales y mensuales. El otro plazo solo informa.
  squeeze: 5 velas o más de compresión media/alta que termina; el lado lo da el impulso.      barrida: perfora un mínimo (máximo) previo de 10 velas y cierra adentro.
  bos / choch: cierre que quiebra el último máximo (mínimo) de 5 velas, a favor / en contra.  fvg_nueva / fvg_vuelta: hueco de 3 velas de 0,25 ATR; aparece / el precio lo toca.
  zona_nueva / zona_vuelta: vela chica seguida de impulso de 1,2 ATR; aparece / el precio entra. crt: vela que perfora el extremo de la anterior y cierra adentro (también mensual, que es la que usa el autor en diario).
  armonico / armonico_prz: Gartley, Bat, Butterfly, Crab completo / el precio entra en la zona de giro proyectada.
  smt: el papel y su referencia (SPY; GGAL en argentinas) no confirman el mismo extremo.      ob_nuevo / ob_vuelta / ob_vuelta1: order block nuevo / cualquier vuelta / la primera vuelta.
  adr: el día recorre su rango promedio de 14 (versión diaria de algo intradiario): cierra en la mitad de abajo = comprar; arriba = vender.
  estacional: el mes que empieza subió 70% o más de los años (8 a 10 años previos) y promedió arriba de cero; al revés para vender.
Agregados míos, fijados acá: ob_con_tendencia (ob_vuelta con estructura alcista) y confluencia (3 señales de compra distintas o más en 5 ruedas).
COMPRAR: contra el promedio del grupo en los mismos días, neto. VENDER: sin costo; sirve si después rinde MENOS que el grupo.
Vara: rango 99% por semestres del lado correcto en los DOS exámenes (CEDEARs desde 12/2016; S&P fuera de CEDEARs desde 2003). Argentinas informa.
Aparte, la estadística del autor (¿sube 1 ATR antes de bajar 1 ATR?) contra cualquier papel ese día, y su cuenta de order blocks con y sin las zonas rotas de entrada.
Fuerza de monedas: no elige papeles; se mira si el dólar más débil / más fuerte de las 8 anticipa al grupo, y si la moneda más fuerte le sigue ganando a la más débil.
No se prueban: sesiones y killzones (horarios dentro del día), calculadora de tamaño (no predice), matriz de correlación (no da señal; la idea ya se probó el 27/12).
Testigos: azar no pasa; tramposa sí. Control: ninguna señal usa datos del futuro. Límite: solo papeles que hoy existen.
"""
import csv, io, json, os, sys, time
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_burbujas as B
import probar_permutacion as PP
import probar_squeeze as Q
from probar_permutacion import atras, rol

r2 = A.r2
RATIOS = [((.618, .618), (.382, .886), (1.13, 1.618), (.786, .786)), ((.382, .5), (.382, .886), (1.618, 2.618), (.886, .886)),
          ((.786, .786), (.382, .886), (1.618, 2.24), (1.27, 1.618)), ((.382, .618), (.382, .886), (2.24, 3.618), (1.618, 1.618))]


def pivotes(X, n, alto):
    """[t] = precio del pivote confirmado en t (el centro está en t-n); nan si no hay."""
    Y = X if alto else -X; s = pd.Series(Y); out = np.full(len(X), np.nan)
    if len(X) < 2 * n + 1: return out
    izq = s.rolling(n + 1).max().to_numpy(); der = s[::-1].rolling(n).max()[::-1].to_numpy()  # izq[c]: c-n..c ; der[c+1]: c+1..c+n
    c = np.arange(n, len(X) - n); ok = (Y[c] >= izq[c]) & (Y[c] > der[c + 1]); out[c[ok] + n] = X[c[ok]]
    return out


def atr14(H, L, C):
    ca = np.r_[np.nan, C[:-1]]; tr = np.where(np.isfinite(ca), np.maximum(H, ca) - np.minimum(L, ca), H - L); a = np.full(len(C), np.nan)
    if len(C) < 14: return a, tr
    a[13] = tr[:14].mean()
    for t in range(14, len(C)): a[t] = (a[t - 1] * 13 + tr[t]) / 14
    return a, tr


def estructura(H, L, C, o):
    h, l = pivotes(H, 5, True).tolist(), pivotes(L, 5, False).tolist(); c = C.tolist(); sH = sL = None; tr = 0; T = np.zeros(len(c), int)
    for t in range(len(c)):
        if h[t] == h[t]: sH = h[t]
        if l[t] == l[t]: sL = l[t]
        up, dn = sH is not None and c[t] > sH, sL is not None and c[t] < sL; antes = tr
        if up: o["choch+" if antes == -1 else "bos+"].append(t); tr = 1; sH = None
        if dn: o["choch-" if antes == 1 else "bos-"].append(t); tr = -1; sL = None
        T[t] = tr
    return T


def barridas(H, L, C, at, o):
    n = 10; ph, pl = pivotes(H, n, True).tolist(), pivotes(L, n, False).tolist(); hi, lo = [], []
    H, L, C, at = H.tolist(), L.tolist(), C.tolist(), at.tolist()
    for t in range(len(C)):
        for lev, s, p in ((hi, "-", ph[t]), (lo, "+", pl[t])):
            alto = s == "-"; toca = [v for v in lev if (H[t] > v if alto else L[t] < v)]
            if toca:
                if any((C[t] < v if alto else C[t] > v) for v in toca): o["barrida" + s].append(t)
                lev[:] = [v for v in lev if v not in toca]
            if p == p:
                k = next((i for i, v in enumerate(lev) if abs(v - p) <= .15 * at[t]), None)
                if k is not None: lev[k] = max(lev[k], p) if alto else min(lev[k], p)
                else:
                    lev.append(p)
                    if len(lev) > 20: lev.pop(0)


def huecos(H, L, C, at, o):
    g = []; H, L, at = H.tolist(), L.tolist(), at.tolist()
    for t in range(2, len(H)):
        k = []
        for top, bot, s in g:
            if (L[t] <= top if s == "+" else H[t] >= bot): o["fvg_vuelta" + s].append(t)
            else: k.append((top, bot, s))
        g = k
        if at[t] != at[t]: continue
        if L[t] > H[t - 2] and L[t] - H[t - 2] >= .25 * at[t]: g.append((L[t], H[t - 2], "+")); o["fvg_nueva+"].append(t)
        if H[t] < L[t - 2] and L[t - 2] - H[t] >= .25 * at[t]: g.append((L[t - 2], H[t], "-")); o["fvg_nueva-"].append(t)
        g = g[-30:]


def zonas(O, H, L, C, at, o):
    z = []; O, H, L, C, at = (x.tolist() for x in (O, H, L, C, at))
    for t in range(1, len(C)):
        k = []
        for v in z:  # [top, bot, lado, pruebas, adentro]
            if (C[t] < v[1] if v[2] == "+" else C[t] > v[0]): continue
            toca = H[t] >= v[1] and L[t] <= v[0]
            if toca and not v[4]: v[3] += 1; o["zona_vuelta" + v[2]].append(t)
            v[4] = toca
            if v[3] >= 3 and not toca: continue
            k.append(v)
        z = k; a = at[t]
        if a == a and abs(C[t] - O[t]) >= 1.2 * a and abs(C[t - 1] - O[t - 1]) <= .6 * a:
            if C[t] > O[t]: z.append([H[t - 1], min(L[t - 1], L[t]), "+", 0, False]); o["zona_nueva+"].append(t)
            else: z.append([max(H[t - 1], H[t]), L[t - 1], "-", 0, False]); o["zona_nueva-"].append(t)
        z = z[-30:]


def bloques(O, H, L, C, at, T5, o):
    n = 8; ph, pl = pivotes(H, n, True).tolist(), pivotes(L, n, False).tolist(); O, H, L, C, at = (x.tolist() for x in (O, H, L, C, at)); z = []; sH = sL = None; bH = bL = 0

    def armar(alc, desde, t):
        k = max(min(t - desde, 400), 1); X = L if alc else H; q = 1; ex = None
        for i in range(1, k + 1):
            if t - i < 0: break
            if ex is None or (X[t - i] < ex if alc else X[t - i] > ex): ex, q = X[t - i], i
        for i in range(q, q + 6):
            if t - i >= 0 and (C[t - i] < O[t - i] if alc else C[t - i] > O[t - i]): q = i; break
        top, bot = H[t - q], L[t - q]
        if not (top > bot and top - bot <= 3 * at[t]): return False
        z.append([top, bot, alc, 0, False]); m = [v for v in z if v[2] == alc]
        if len(m) > 6: z.remove(m[0])
        return True

    for t in range(len(C)):
        if ph[t] == ph[t]: sH, bH = ph[t], t - n
        if pl[t] == pl[t]: sL, bL = pl[t], t - n
        k = []
        for v in z:
            top, bot, alc, pr, lejos = v; s = "+" if alc else "-"
            if (C[t] < bot if alc else C[t] > top):
                if pr == 0 and lejos: o["ob_rota_en_la_primera" + s].append(t)
                continue
            if not lejos and (L[t] > top if alc else H[t] < bot): v[4] = lejos = True
            if lejos and (L[t] <= top if alc else H[t] >= bot):
                v[4] = False; v[3] += 1; o["ob_vuelta" + s].append(t)
                if v[3] == 1: o["ob_vuelta1" + s].append(t)
                if T5[t] == (1 if alc else -1): o["ob_con_tendencia" + s].append(t)
            k.append(v)
        z = k
        if sH is not None and C[t] > sH:
            if armar(True, bH, t): o["ob_nuevo+"].append(t)
            sH = None
        if sL is not None and C[t] < sL:
            if armar(False, bL, t): o["ob_nuevo-"].append(t)
            sL = None


def armonicos(H, L, C, o):
    n = 5; tf = .08; ph, pl = pivotes(H, n, True).tolist(), pivotes(L, n, False).tolist(); H, L, C = H.tolist(), L.tolist(), C.tolist(); pv = []; seq = 0; ult = (-1, -1); pot = []
    en = lambda v, r: r[0] * (1 - tf) <= v <= r[1] * (1 + tf)
    for t in range(len(C)):
        a, b = ph[t] == ph[t], pl[t] == pl[t]; q = []
        if a and b: q = [(pl[t], -1), (ph[t], 1)] if pv and pv[-1][1] == 1 else [(ph[t], 1), (pl[t], -1)]
        elif a: q = [(ph[t], 1)]
        elif b: q = [(pl[t], -1)]
        for p, s in q:
            if pv and pv[-1][1] == s:
                if not (p > pv[-1][0] if s == 1 else p < pv[-1][0]): continue
                pv[-1] = (p, s)
            else: pv.append((p, s)); seq += 1; pv = pv[-12:]
            if len(pv) >= 5:
                X, Aa, Bb, Cc, D = (v[0] for v in pv[-5:]); xa, ab, bc, cd = abs(Aa - X), abs(Bb - Aa), abs(Cc - Bb), abs(D - Cc)
                if xa and ab and bc:
                    f = next((i for i, r in enumerate(RATIOS) if en(ab / xa, r[0]) and en(bc / ab, r[1]) and en(cd / bc, r[2]) and en(abs(Aa - D) / xa, r[3])), None)
                    if f is not None and (seq, f) != ult: ult = (seq, f); o["armonico" + ("+" if pv[-1][1] == -1 else "-")].append(t)
            pot = []
            if len(pv) >= 4:
                X, Aa, Bb, Cc = (v[0] for v in pv[-4:]); xa, ab, bc = abs(Aa - X), abs(Bb - Aa), abs(Cc - Bb)
                if xa and ab and bc:
                    d = 1 if pv[-1][1] == 1 else -1
                    for r in RATIOS:
                        if en(ab / xa, r[0]) and en(bc / ab, r[1]):
                            u = [Aa - d * xa * r[3][0] * (1 - tf), Aa - d * xa * r[3][1] * (1 + tf)]; w = [Cc - d * bc * r[2][0] * (1 - tf), Cc - d * bc * r[2][1] * (1 + tf)]
                            zt, zb = min(max(u), max(w)), max(min(u), min(w))
                            if zt > zb: pot.append([zt, zb, d, 0])
        for v in pot:
            if v[3] == 2: continue
            if (C[t] < v[1] if v[2] == 1 else C[t] > v[0]): v[3] = 2
            elif v[3] == 0 and (L[t] <= v[0] if v[2] == 1 else H[t] >= v[1]): v[3] = 1; o["armonico_prz" + ("+" if v[2] == 1 else "-")].append(t)


def smt(H, L, C, X, o):
    """X = (máximo, mínimo, cierre) de la referencia en las mismas velas."""
    h2, l2, c2 = X; s = lambda v: pd.Series(v); rx, ry = s(np.log(C)).diff(), s(np.log(c2)).diff(); ok = rx.notna() & ry.notna(); x, y = rx.where(ok, 0.) * 1000, ry.where(ok, 0.) * 1000

    def cor(n):
        m = lambda v: v.rolling(n).mean()
        a, b = m(x), m(y); u, w = m(x * x) - a * a, m(y * y) - b * b
        return ((m(x * y) - a * b) / np.sqrt((u * w).where((u > 0) & (w > 0)))).to_numpy()

    c = cor(500); c = np.where(np.isfinite(c), c, cor(100)); inv = np.nan_to_num(c, nan=1.) < 0; hh, ll = np.where(inv, -l2, h2), np.where(inv, -h2, l2)
    hw, lw = s(hh).rolling(7).max().shift(2).to_numpy(), s(ll).rolling(7).min().shift(2).to_numpy()
    for p, w, k in ((pivotes(H, 5, True), hw, "smt-"), (pivotes(L, 5, False), lw, "smt+")):
        u = None
        for t in np.flatnonzero(np.isfinite(p)):
            if u and t - u[2] <= 120 and (p[t] - u[0]) * (w[t] - u[1]) < 0: o[k].append(t)
            u = (p[t], w[t], t)


def crt(H, L, C, at, o, nom="crt"):
    for t in range(1, len(C)):
        a, b = H[t] > H[t - 1], L[t] < L[t - 1]
        if a != b and at[t - 1] == at[t - 1] and H[t - 1] - L[t - 1] >= .5 * at[t - 1] and L[t - 1] < C[t] < H[t - 1]: o[nom + ("-" if a else "+")].append(t)


def squeeze(H, L, C, tr, o):
    s = pd.Series; de = 2 * s(C).rolling(20).std(ddof=0).to_numpy(); ra = s(tr).rolling(20).mean().to_numpy(); on = de < 1.5 * ra
    mom = Q.recta((C - ((s(H).rolling(20).max() + s(L).rolling(20).min()).to_numpy() / 2 + s(C).rolling(20).mean().to_numpy()) / 2)[:, None])[:, 0]; r = 0
    for t in range(len(C)):
        if on[t]: r += 1
        else:
            if r >= 5 and mom[t] == mom[t]: o["squeeze" + ("+" if mom[t] >= 0 else "-")].append(t)
            r = 0


def un_papel(O, H, L, C, X, diario):
    """Todas las señales de un papel (series sin huecos): {nombre: [velas]}."""
    o = defaultdict(list); at, tr = atr14(H, L, C); T5 = estructura(H, L, C, o); barridas(H, L, C, at, o); huecos(H, L, C, at, o); zonas(O, H, L, C, at, o); bloques(O, H, L, C, at, T5, o); armonicos(H, L, C, o)
    if X is not None: smt(H, L, C, X, o)
    crt(H, L, C, at, o); squeeze(H, L, C, tr, o)
    if diario:
        adr = pd.Series(H - L).rolling(14).mean().shift().to_numpy(); u = H - L >= adr; m = (H + L) / 2; o["adr+"] = list(np.flatnonzero(u & (C < m))); o["adr-"] = list(np.flatnonzero(u & (C > m)))
    return o


def velas(P, clave):
    """Velas más largas: devuelve el panel y la última rueda de cada una (sin la última, que puede estar incompleta)."""
    k = np.array(clave); ini = np.flatnonzero(np.r_[True, k[1:] != k[:-1]]); fin = np.r_[ini[1:] - 1, len(k) - 1]
    W = {"O": np.array([P["O"][a:b + 1][0] for a, b in zip(ini, fin)]), "H": np.fmax.reduceat(P["H"], ini), "L": np.fmin.reduceat(P["L"], ini), "C": P["C"][fin]}
    return {x: v[:-1] for x, v in W.items()}, fin[:-1]


def tablero(W, fin, forma, ref, diario):
    """Matrices de señales en el calendario diario."""
    S = {}
    for j in range(forma[1]):
        C = W["C"][:, j]; b = np.flatnonzero(np.isfinite(C) & np.isfinite(W["O"][:, j]))
        if len(b) < 60: continue
        b = b[0]; v = [W[x][b:, j] for x in "OHLC"]; X = None if ref is None or j == ref[1] else tuple(ref[0][x][b:] for x in "HLC")
        for n, ts in un_papel(*v, X, diario).items():
            if len(ts): S.setdefault(n, np.zeros(forma, bool))[fin[np.array(ts, int) + b], j] = True
    return S


def mensuales(P, fe):
    M, fin = velas(P, [f[:7] for f in fe]); S = {n: np.zeros(P["C"].shape, bool) for n in ("crt_mes+", "crt_mes-", "estacional+", "estacional-")}; mes = np.array([int(fe[i][5:7]) for i in fin])
    for j in range(P["C"].shape[1]):
        C = M["C"][:, j]; k = np.flatnonzero(np.isfinite(C) & np.isfinite(M["O"][:, j]))
        if len(k) < 20: continue
        b = k[0]; H, L, C = (M[x][b:, j] for x in "HLC"); o = defaultdict(list); crt(H, L, C, atr14(H, L, C)[0], o, "crt_mes")
        for n, ts in o.items(): S[n][fin[np.array(ts) + b], j] = True
        r = np.r_[np.nan, C[1:] / C[:-1] - 1]
        for t in range(len(C)):  # al cierre del mes t se mira el mes que viene
            q = r[[i for i in range(t - 11, 0, -12)][:10]]
            if len(q) < 8: continue
            if q.mean() > 0 and (q > 0).mean() >= .7: S["estacional+"][fin[t + b], j] = True
            if q.mean() < 0 and (q > 0).mean() <= .3: S["estacional-"][fin[t + b], j] = True
    return S


def uno_a_uno(P, at):
    """La cuenta del autor: 1 si toca +1 ATR antes que -1 ATR desde el cierre (los dos el mismo día = no); nan si en 50 ruedas no toca ninguno."""
    def lado(alc):
        C, H, L = P["C"], P["H"], P["L"]; out = np.full(C.shape, np.nan); T = len(C)
        for k in range(1, 51):
            u, d = H[k:] >= C[:T - k] + at[:T - k], L[k:] <= C[:T - k] - at[:T - k]; vive = np.isnan(out[:T - k]); g = (u & ~d) if alc else (d & ~u)
            out[:T - k] = np.where(vive & (u | d), g.astype(float), out[:T - k])
        return out
    return {"+": lado(True), "-": lado(False)}


def acierto(S, W, F, sem, R):
    d, j = PP.unicas(S, np.where(np.isfinite(F), W, np.nan), 1)
    if len(d) < 40: return None
    with np.errstate(all="ignore"): g = np.nanmean(np.where(np.isfinite(F), W, np.nan), 1)[d] * 100
    x = W[d, j] * 100 - g; return {"casos": len(d), "acierta": r2(W[d, j].mean() * 100), "cualquiera": r2(g.mean()), "dif_rango99": B.rango(x, sem[d], R)}


def medir(nom, P, fe, desde, ref, tks):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); i0 = max(np.searchsorted(fe, desde), 260); v = {}
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); F = {h: PP.futuro(P, h) for h in (20, 60)}; corta = lambda S: np.where((np.arange(T)[:, None] >= i0) & np.isfinite(atras(C, 60)), S, False)
    dice(papeles=N, desde=fe[i0], hasta=fe[-1]); t0 = time.time(); D = {x: P[x] for x in "OHLC"}
    if isinstance(ref, str): q = tks.index(ref); rd = ({x: P[x][:, q] for x in "HLC"}, q)
    else: rd = (ref, -1)
    sm = [str(pd.Timestamp(f).to_period("W")) for f in fe]; W, fin = velas(P, sm); rp = {x: np.repeat(np.asarray(rd[0][x])[:, None], 1, 1) for x in "HLC"}; rp["O"] = rp["C"]; rw = velas(rp, sm)[0]
    with np.errstate(all="ignore"):
        SD = tablero(D, np.arange(T), (T, N), rd, True); SS = tablero(W, fin, (T, N), ({x: rw[x][:, 0] for x in "HLC"}, rd[1]), False); SM = mensuales(P, fe)
        S = {**{"D_" + n: s for n, s in SD.items()}, **{"S_" + n: s for n, s in SS.items()}, **{"M_" + n: s for n, s in SM.items()}}
        con = sum((pd.DataFrame(SD[n].astype(float)).rolling(5, min_periods=1).max().to_numpy() for n in SD if n[-1] == "+" and n[:-1] in ("squeeze", "barrida", "choch", "bos", "fvg_vuelta", "zona_vuelta", "crt", "armonico", "smt", "ob_vuelta")), np.zeros((T, N)))
        S["D_confluencia+"] = (con >= 3) & ~(np.vstack([np.zeros((1, N)), con[:-1]]) >= 3)
        # control: con la serie cortada, las señales ya dadas no cambian
        for j in range(0, N, max(1, N // 6)):
            b = np.flatnonzero(np.isfinite(C[:, j]) & np.isfinite(P["O"][:, j]))[0]
            if T - b < 900: continue
            X = None if j == rd[1] else tuple(np.asarray(rd[0][x])[b:] for x in "HLC"); f = lambda z: un_papel(*[P[x][b:, j][:z] for x in "OHLC"], None if X is None else tuple(x[:z] for x in X), True); a, c = f(None), f(-333); z = T - b - 333
            mal = [n for n in set(a) | set(c) if [t for t in a.get(n, []) if t < z] != list(c.get(n, []))]
            if mal: raise SystemExit(f"usa datos del futuro: {tks[j]} {mal}")
        at = Q.cuentas(P)["atr"]; U = uno_a_uno(P, at)
    dice(control="ninguna señal usa el futuro", segundos=round(time.time() - t0))
    for n in sorted(S):
        if "ob_rota" in n: continue
        com = n[-1] == "+"; h = 20 if n[0] == "D" or "estacional" in n else 60; s = corta(S[n]); o = Q.comprar(s, F[h], h, sem, R, 1.2 if com else 0); v[n] = o.get("pasa")
        ot = Q.comprar(s, F[80 - h], 80 - h, sem, R, 1.2 if com else 0); dice(señal=n, plazo=h, **o, otro_plazo=[80 - h, ot.get("neto"), ot.get("rango99")], un_atr=acierto(s, U[n[-1]], F[20], sem, R))
    for l in "+-":  # la estadística de la primera vuelta al order block, como la cuenta el autor y con las zonas que se rompieron ahí mismo
        a, b = corta(S["D_ob_vuelta1" + l]), corta(S.get("D_ob_rota_en_la_primera" + l, np.zeros((T, N), bool))); w = U[l][a & np.isfinite(U[l])]; dice(order_blocks=l, como_el_autor=r2(w.mean() * 100), casos=len(w), rotas_que_no_cuenta=int(b.sum()), contandolas=r2(w.sum() / (len(w) + b.sum()) * 100))
    for n, s in {"testigo_azar": corta(R.random(C.shape) < .01), "testigo_tramposa": corta((F[20] > 3) & (R.random(C.shape) < .02))}.items(): o = Q.comprar(s, F[20], 20, sem, R); v[n] = o.get("pasa"); dice(prueba=n, **o)
    return v, F, sem, i0


def monedas(F, fe, sem, i0):
    from mesa.datos import gratis
    sg = {"EUR": 1, "GBP": 1, "AUD": 1, "NZD": 1, "JPY": -1, "CHF": -1, "CAD": -1}; V = {"USD": np.zeros(len(fe))}
    for m, s in sg.items():
        z = pd.Series({x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv(f"{m}USD=X" if s > 0 else f"USD{m}=X", "max")}).reindex(fe).ffill().to_numpy(float); V[m] = s * np.log(z)
    N = list(V); X = np.array([V[m] for m in N]).T; r = X - atras(X, 20); f = pd.DataFrame((r - (r.sum(1, keepdims=True) - r) / 7) * 100).ewm(span=3, adjust=False).mean().to_numpy(); R = np.random.default_rng(1)
    ok = np.isfinite(f).all(1) & (np.arange(len(fe)) >= i0); f = np.where(ok[:, None], f, 0); mx, mn = f.argmax(1), f.argmin(1); t = np.arange(len(fe))
    for h in (20, 60):
        with np.errstate(all="ignore"): g = np.nanmean(F[h], 1)
        b = ok & np.isfinite(g); base = g[b].mean()
        for k, s in (("dolar_mas_debil", mn == 0), ("dolar_mas_fuerte", mx == 0)):
            q = b & s; print("@@ MONEDAS", json.dumps({"caso": k, "plazo": h, "dias": int(q.sum()), "grupo_despues": r2(g[q].mean()), "cualquier_dia": r2(base), "dif_rango99": B.rango(g[q] - base, sem[q], R)}), flush=True)
        z = np.full(len(fe), np.nan); q = np.flatnonzero(ok[:-h]); z[q] = ((X[q + h, mx[q]] - X[q, mx[q]]) - (X[q + h, mn[q]] - X[q, mn[q]])) * 100; q = np.isfinite(z)
        print("@@ MONEDAS", json.dumps({"caso": "la_mas_fuerte_contra_la_mas_debil", "plazo": h, "dias": int(q.sum()), "sigue_ganando": r2(z[q].mean()), "rango99": B.rango(z[q], sem[q], R)}), flush=True)


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; spy = [x["fecha"] for x in sp]; ref = {k.upper(): np.array([x[k] for x in sp], float) for k in "hlc"}
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, tk = PP.panel(lim(A.bajar(ced, "max")), spy); x, F, sem, i0 = medir("CEDEARS", P, spy, "2016-12-27", ref, tk); monedas(F, spy, sem, i0)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    P, tk = PP.panel(lim(A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")), spy); y, F, sem, i0 = medir("SP", P, spy, "2002", ref, tk); monedas(F, spy, sem, i0)
    print("@@ VARA pasan las dos:", json.dumps([n for n in x if x.get(n) and y.get(n)]), "| solo CEDEARs:", json.dumps([n for n in x if x.get(n) and not y.get(n)]), "| solo S&P:", json.dumps([n for n in y if y.get(n) and not x.get(n)]), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, tk = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe, "0", "GGAL", tk)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
