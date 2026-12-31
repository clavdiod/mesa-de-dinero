"""30/12/2026 (pedido de Clau, por un tweet de @vc_btxcap): banda roja/azul que junta soportes dinámicos, tendencia, impulso y flujo de dinero.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

El tweet no da fórmulas: esta es una versión propia, fijada ANTES de mirar resultados; no se ajusta. Todo con el cierre; se opera al día siguiente.
  BANDA = entre las medias exponenciales de 21 y 55 (soporte y resistencia dinámicos).
  NOTA de -4 a +4, un punto por cada una:
    estructura: EMA21 arriba de EMA55 y EMA55 más alta que 10 ruedas antes (+1); las dos al revés (-1).
    lugar: cierra arriba de la banda (+1) o debajo (-1).   impulso: RSI14 > 55 (+1) o < 45 (-1).   flujo: Chaikin Money Flow 20 > 0,05 (+1) o < -0,05 (-1).
  ROJA (alcista) desde que la nota llega a +3; AZUL (bajista) desde que llega a -3; en el medio sigue como estaba.
  ARRANQUE = pasa de azul a roja. RUPTURA = pasa de roja a azul.
  RETROCESO confirmado = roja hace 5 ruedas o más; en las últimas 5 el mínimo tocó la banda; hoy cierra arriba de la banda y del cierre de ayer, ayer no
    cerraba arriba de la banda o la tocó, con RSI > 50 y flujo > 0.
  PISO = azul; mínimo de 60 ruedas y RSI < 30 en las últimas 10; hoy cierra arriba del máximo de las 5 previas con 1,5 veces el volumen normal.
  TECHO = roja; máximo de 60 ruedas en las últimas 10; RSI 10 puntos o más debajo de su mejor de 60; flujo < 0 y cierra debajo de la EMA10.

1) COMPRA. Principal: RETROCESO, se vende con la RUPTURA. Informan: ARRANQUE, PISO (sale debajo del mínimo de 20), RETROCESO a 60 ruedas fijas, y
   RETROCESO "solo precio" (sin pedir impulso ni flujo: ¿suma algo la combinación?). Comisión 1,2%. Un papel no se repite mientras está abierto.
   Vara, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002):
     (a) neto > 0 y le gana al grupo en las mismas ruedas, rango 95% (por semestres) sobre cero;  (b) no rinde menos que comprar lo mismo y mantenerlo 120 ruedas;
     (c) en el 30% final de los días, con comisión doble, sigue ganándole al grupo.   Testigo: "tramposa" (mira el futuro) tiene que ganarle al grupo.
2) VENTA. Mismos casos que Supertrend: compra cualquiera arriba de la media de 200, una por papel cada 60 ruedas, seguida 60 (120 informa).
   HOY = la mesa: tope 8%, mitad de lo ganado desde +5%, y desde el objetivo (+12%) 20% debajo del máximo, nunca debajo de la compra ni de la alarma ya puesta.
   HOY_O_AZUL = HOY y además vende con la RUPTURA.  AZUL_TRAS_OBJETIVO = HOY hasta el objetivo; después, la RUPTURA en lugar del 20% (mismos pisos).
   HOY_O_TECHO = HOY y además vende con el TECHO.  AZUL_SOLA informa.  AZUL_CORRIDA = HOY_O_AZUL con las rupturas corridas 250 ruedas (testigo: vender por azar).
   Vara, en los DOS exámenes: GANA si le gana a HOY reinvirtiendo, rango 95% sobre cero. CUIDA si el peor 5% mejora 1 punto o más, cuesta 0,25 o menos y
   mejora más que la corrida.
3) AVISO (informa): qué hizo el papel 20 ruedas después de cada cartel contra el grupo; cuántas rupturas se dan vuelta en 20 ruedas; y cuánto había caído ya
   desde el máximo de 60 ruedas cuando la ruptura se pudo vender de verdad.
Límite: solo papeles que hoy existen (favorece a mantener y al grupo).
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_kell as KE
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def senales(P):
    H, L, C, V = (P[k] for k in "HLCV"); T, N = C.shape
    ew = lambda x, a: pd.DataFrame(x).ewm(alpha=a, adjust=False, min_periods=int(2 / a - 1)).mean().to_numpy(); ema = lambda n: ew(C, 2 / (n + 1))
    hubo = lambda S, n: rol(S.astype(float), n, "sum") > 0
    with np.errstate(all="ignore"):
        e10, e21, e55 = ema(10), ema(21), ema(55); d = C - atras(C, 1); up, dn = ew(np.maximum(d, 0), 1 / 14), ew(np.maximum(-d, 0), 1 / 14)
        rsi = 100 - 100 / (1 + up / np.maximum(dn, 1e-12)); q = np.where(H > L, (2 * C - H - L) / np.where(H > L, H - L, 1), 0) * V
        cmf = rol(q, 20, "sum") / np.maximum(rol(V, 20, "sum"), 1e-9); alto, bajo = np.maximum(e21, e55), np.minimum(e21, e55); sube = e55 > atras(e55, 10); baja = e55 < atras(e55, 10)
        nota = ((e21 > e55) & sube).astype(int) - ((e21 < e55) & baja) + (C > alto).astype(int) - (C < bajo) + (rsi > 55).astype(int) - (rsi < 45) + (cmf > .05).astype(int) - (cmf < -.05)
        ini = np.isfinite(atras(e55, 10)) & np.isfinite(cmf); est = pd.DataFrame(np.where(ini & (nota >= 3), 1., np.where(ini & (nota <= -3), -1., np.nan))).ffill().fillna(0).to_numpy()
        ant = atras(est, 1); firme = rol((est == 1).astype(float), 5, "sum") == 5; toca = L <= alto; antes_no = (atras(C, 1) <= atras(alto, 1)) | (atras(L, 1) <= atras(alto, 1))
        precio = firme & hubo(toca, 5) & (C > alto) & (C > atras(C, 1)) & antes_no
        mn20 = atras(rol(L, 20, "min"), 1); v20 = atras(rol(V, 20, "mean"), 1); vr = np.nan_to_num(V / v20)
        piso = (est == -1) & hubo(L <= rol(L, 60, "min"), 10) & hubo(rsi < 30, 10) & (C > atras(rol(H, 5, "max"), 1)) & (vr >= 1.5)
        techo = (est == 1) & hubo(H >= rol(H, 60, "max"), 10) & (rsi <= rol(rsi, 60, "max") - 10) & (cmf < 0) & (C < e10)
    return dict(est=est, arranque=(est == 1) & (ant == -1), ruptura=(est == -1) & (ant == 1), retroceso=precio & (rsi > 50) & (cmf > 0), solo_precio=precio, piso=piso, techo=techo, bajo=bajo, mn20=mn20, vr=vr)


def indice(C):
    with np.errstate(all="ignore"): return np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()


def operar(P, sal, t, j, plazo=None):
    """Entra en t+1; sale el día siguiente al primer cierre que da la salida, o al cierre de `plazo` ruedas."""
    X, C = P[PP.OPC["entrada"]], P["C"]; e = t + 1; n = len(C); z = n - 1 if plazo is None else min(n - 1, t + plazo)
    if plazo is not None: return e, X[e, j], z, C[z, j], "plazo" if t + plazo <= n - 1 else "abierta"
    m = sal[e:z, j]; k = int(m.argmax()) if len(m) else 0
    return (e, X[e, j], e + k + 1, X[e + k + 1, j], "salida") if len(m) and m[k] else (e, X[e, j], n - 1, C[-1, j], "abierta")


def compra(nom, P, K, fe, desde="0", hasta="9"):
    C = P["C"]; R = np.random.default_rng(20261230); X = P[PP.OPC["entrada"]]; I = indice(C); ok = np.isfinite(PP.futuro(P, 5)); F20 = PP.futuro(P, 20); azul = K["est"] == -1
    with np.errstate(all="ignore"): caro = C < K["mn20"]; tr = K["retroceso"] & (F20 > 5)
    var = {"RETROCESO": (K["retroceso"], azul, K["bajo"], None), "ARRANQUE": (K["arranque"], azul, K["bajo"], None), "PISO": (K["piso"], caro, K["mn20"], None),
           "RETROCESO a 60 ruedas": (K["retroceso"], azul, K["bajo"], 60), "RETROCESO solo precio": (K["solo_precio"], azul, K["bajo"], None), "tramposa": (tr, azul, K["bajo"], None)}
    a, z = max(201, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7)
    sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}; dice(nom, {"papeles": C.shape[1], "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z]})
    for k, (S, sal, st, pl) in var.items():
        ops = []
        for j in range(C.shape[1]):
            lib = -1
            for t in np.flatnonzero(S[a:z, j] & ok[a:z, j]) + a:
                if t < lib or not st[t, j] < X[t + 1, j]: continue
                r = operar(P, sal, t, j, pl); ops.append((t, j, *r)); lib = r[2]
        if len(ops) < 60: dice(nom, {"regla": k, "pocas": len(ops)}); continue
        T, J, E, s = (np.array([o[i] for o in ops]) for i in (0, 1, 2, 4)); pe, ps = np.array([o[3] for o in ops]), np.array([o[5] for o in ops])
        b = (ps / pe - 1) * 100; n = b - COSTO; ini = E - 1 if PP.OPC["entrada"] == "O" else E; gr = (np.exp(I[np.maximum(s, ini)] - I[ini]) - 1) * 100; g = n - gr; fi = T >= corte
        q = np.flatnonzero(E + 120 < len(C)); fin = E[q] + 120; man = C[fin, J[q]] / pe[q]; rot = np.where(s[q] < fin, ps[q] / pe[q] * (1 - COSTO / 100) * np.exp(I[fin] - I[np.minimum(s[q], fin)]), man); d = (rot - man) * 100
        f = {"regla": k, "n": len(ops), "neto": r2(n.mean()), "neto_rango95": A.rango(n, sem[T], R), "mediana": r2(np.median(n)), "ganan_pct": r2((n > 0).mean() * 100), "ganadora_y_perdedora": [r2(n[n > 0].mean()), r2(n[n <= 0].mean())],
             "ruedas": r2(np.mean(s - E)), "sin_costo_contra_grupo": [r2((b - gr).mean()), A.rango(b - gr, sem[T], R)], "contra_grupo": [r2(g.mean()), A.rango(g, sem[T], R)], "final_costo_doble_contra_grupo": [int(fi.sum()), r2((g[fi] - COSTO).mean()) if fi.any() else None],
             "contra_mantener_120": [r2(d.mean()), A.rango(d, sem[T[q]], R)], "peor5_vendiendo_y_manteniendo": [r2(A.peor(rot) * 100 - 100), r2(A.peor(man) * 100 - 100)], "sin_5pct_mejores": r2(np.sort(n)[: -max(1, len(n) // 20)].mean()), "abiertas": sum(o[6] == "abierta" for o in ops)}
        if k in ("RETROCESO", "ARRANQUE"): c = KE.cartera(ops, P, K, st, I, a, z); f["cartera"] = {("banda" if x == "kell" else x): v for x, v in c.items()}
        v = [bool(n.mean() > 0 and f["contra_grupo"][1][0] > 0), bool(d.mean() >= 0), bool(fi.any() and (g[fi] - COSTO).mean() > 0)]; f["a_b_c"] = v; f["pasa"] = all(v); res[k] = f; dice(nom, f)
    return res


def venta(nom, P, K, fe, desde="0", hasta="9"):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261230); out = {}; I = np.exp(indice(C)); d, j = A.casos(P, "compra", np.searchsorted(fe, desde), np.searchsorted(fe, hasta))
    if len(d) < 60: dice(nom, {"venta_pocos": len(d)}); return out
    s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])[d]; b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); jj = j[:, None]; cor = np.roll(K["ruptura"], 250, 0)
    for HP in (60, 120):
        k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, jj]; fin = C[d + HP, j] / b
        m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
        mitad = np.where(m >= B * 1.05, B + (m - B) / 2, np.broadcast_to(B * .92, m.shape)); si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1)
        piso = np.maximum(B, mitad[n, q][:, None]); hoy = c <= np.where(toco, np.maximum(piso, m * .8), mitad); rup, te = K["ruptura"][t, jj], K["techo"][t, jj]
        v = {"HOY": hoy, "HOY_O_AZUL": hoy | rup, "AZUL_TRAS_OBJETIVO": np.where(toco, (c <= piso) | rup, c <= mitad), "HOY_O_TECHO": hoy | te, "AZUL_SOLA": rup, "AZUL_CORRIDA": hoy | cor[t, jj]}
        o = {"MANTENER": (fin, fin, n < 0)}
        for x, h in v.items():
            hay = h.any(1); e = d + 1 + np.where(hay, h.argmax(1), 0) + 1; p = en[e, j] / b; o[x] = (np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin), np.where(hay, p * (1 - COSTO / 200), fin), hay)
        y = o["HOY"]; lle = si.any(1); res = {}; dice(nom, {"venta_ruedas": HP, "n": len(d), "papeles": len(set(j)), "llegan_al_objetivo": r2(lle.mean() * 100), "desde": fe[d.min()], "hasta": fe[d.max()]})
        for x, (ro, ca, hay) in o.items():
            res[x] = f = {"alarma": x, "reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "terminan_ganando": r2((ca > 1).mean() * 100), "saltan": r2(hay.mean() * 100),
                 "contra_hoy": [r2((ro - y[0]).mean() * 100), A.rango((ro - y[0]) * 100, s, R)], "solo_las_que_llegan": r2((ro - y[0])[lle].mean() * 100), "cambia_en_pct": r2((ro != y[0]).mean() * 100)}
            dice(nom, {"HP": HP, **f})
        for x in res:
            f = res[x]; me = f["peor5"] - res["HOY"]["peor5"]; f["gana"] = f["contra_hoy"][1][0] > 0; f["cuida"] = me >= 1 and f["contra_hoy"][0] >= -.25 and me > res["AZUL_CORRIDA"]["peor5"] - res["HOY"]["peor5"]
        out[HP] = res
    return out


def aviso(nom, P, K, fe, desde="0", hasta="9"):
    C, H = P["C"], P["H"]; R = np.random.default_rng(1); F = PP.futuro(P, 20); a, z = max(201, int(np.searchsorted(fe, desde))), min(len(fe) - 21, int(np.searchsorted(fe, hasta))); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    with np.errstate(all="ignore"): G = F - np.nanmean(F, axis=1)[:, None]
    for k in ("arranque", "retroceso", "piso", "techo", "ruptura"):
        d, j = PP.unicas(K[k][:z], G[:z], 1 if k in ("arranque", "ruptura") else 20); m = d >= a; d, j = d[m], j[m]
        if len(d) < 40: dice(nom, {"cartel": k, "pocos": len(d)}); continue
        f = {"cartel": k, "n": len(d), "despues_20": r2(F[d, j].mean()), "contra_grupo": [r2(G[d, j].mean()), A.rango(G[d, j], sem[d], R)], "suben_pct": r2((F[d, j] > 0).mean() * 100)}
        if k in ("ruptura", "arranque"):
            otro = K["arranque" if k == "ruptura" else "ruptura"]; f["se_da_vuelta_en_20_pct"] = r2(np.mean([otro[x + 1:x + 21, w].any() for x, w in zip(d, j)]) * 100)
        if k == "ruptura":
            mx = rol(H, 60, "max")[d, j]; f["ya_habia_caido_desde_el_maximo"] = r2(np.nanmedian(P[PP.OPC["entrada"]][d + 1, j] / mx - 1) * 100)
        dice(nom, f)


def todo(nom, P, K, fe, **q): aviso(nom, P, K, fe, **q); return compra(nom, P, K, fe, **q), venta(nom, P, K, fe, **q)


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); K = senales(P); todo("CEDEARS_2002_2016", P, K, spy, hasta="2016-07"); c1, v1 = todo("EXAMEN_CEDEARS", P, K, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); c2, v2 = todo("EXAMEN_SP", P, senales(P), spy)
    print("@@ VARA COMPRA", {k: [c1[k]["pasa"], c2[k]["pasa"]] for k in c1 if k in c2}, "tramposa le gana al grupo", [c["tramposa"]["contra_grupo"][1][0] > 0 for c in (c1, c2)], flush=True)
    print("@@ VARA VENTA", {h: {x: {q: [bool(z[h][x][q]) for z in (v1, v2)] for q in ("gana", "cuida")} for x in v1[h] if x not in ("HOY", "MANTENER")} for h in (60, 120)}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); todo("ARGENTINAS", P, senales(P), fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
