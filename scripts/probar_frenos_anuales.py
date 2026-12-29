"""29/12/2026 (Clau): avisos a -5% y -8% en el año, sobre toda la plata. ¿Frenar compras ahí ayuda o hace perder ganancia?
SOLO PRUEBA, fuentes públicas. NO mezclar en main. Definido ANTES de mirar. Misma cartera simulada de probar_guia_tres.py ("sin_perdedoras").
Plata invertida: como mucho 40% del total (montos x 0,4), lo que se le sugirió a Clau; con 100% informa. El resto en efectivo a 0%.
El año arranca en cada uno de los 12 meses posibles (6 sorteos por arranque) para no depender de enero. Referencia = valor al empezar ese año.
  NADA. FRENO8 (principal): si un cierre queda 8% abajo, no hay compras nuevas hasta volver arriba de -5% o empezar otro año; lo comprado sigue igual.
  FRENO5: igual, a -5% y hasta volver a -3%. MITAD5: a -5% compra la mitad hasta volver a -3%. VENDER8: a -8% vende todo al cierre y espera al año siguiente.
Vara (40%, en los DOS exámenes): sirve si cierran 8% abajo menos años que con NADA y no pierde más de 0,3 puntos por año en promedio.
Límites: "revisar papel por papel" no se puede simular; años que se pisan (el rango se sortea por semestres); solo papeles que hoy existen."""
import probar_guia_tres as G
from multiprocessing import Pool
from probar_guia_tres import *

VAR = {"NADA": None, "FRENO8": (-.08, -.05, 0, False), "FRENO5": (-.05, -.03, 0, False), "MITAD5": (-.05, -.03, .5, False), "VENDER8": (-.08, 9, 0, True)}
M_ = None


def cartera_f(a):
    var, g, ini, semilla = a; M = M_; R = np.random.default_rng(semilla); C = M.P["C"]; caja, ab, orden, ref, fr = 1.0, {}, [], 1.0, False; V, inv, act = np.ones(M.T), np.zeros(M.T), 0; an = []; reg = VAR[var]
    for t in range(M.lo, M.T):
        if M.fe[t][:7] != M.fe[t - 1][:7] and int(M.fe[t][5:7]) == ini:
            if an and an[-1][2] is None: an[-1][2] = V[t - 1] / ref - 1
            ref, fr = V[t - 1], False; an.append([t, 0.0, None])
        for j, r, i, w in orden:
            e, x, q = M.op(r, i, j); m = min(w * V[t - 1], caja, g * V[t - 1] - (inv[t - 1] * V[t - 1] if t > M.lo else 0) - sum(b[3] for b in ab.values() if b[4] == t))
            if m < .002 * g * V[t - 1]: continue
            caja -= m; ab[j] = (m / (e * (1 + K.PUNTA)), x, q, m, t)
        for j in [j for j, b in ab.items() if b[2] == t]:
            u, x, *_ = ab.pop(j); caja += u * x * (1 - K.PUNTA)
        val = sum(b[0] * C[t, j] for j, b in ab.items()); V[t] = caja + val; y = V[t] / ref - 1
        if an: an[-1][1] = min(an[-1][1], y)
        if reg:
            antes = fr; fr = y <= reg[0] or (fr and y < reg[1]); act += fr and not antes
            if reg[3] and fr and ab: caja += val * (1 - K.PUNTA); ab = {}; V[t] = caja; val = 0
        inv[t] = val / V[t]; orden = []; k = g * (reg[2] if reg and fr else 1); cand = [(j, r) for r in range(len(M.reglas)) for j in M.dia[r][t]]
        for c in R.permutation(len(cand)) if cand else ():          # el sorteo se gasta igual en todas las variantes
            j, r = cand[c]
            if len(orden) == K.MAXD: break
            if j in ab or any(j == o[0] for o in orden): continue
            w = M.peso("sin_perdedoras", r, t, j, 1) * k
            if w > 0: orden.append((j, r, t, w))
    return np.diff(np.log(V[M.lo:])), inv[M.lo:].mean(), [(b, c) for _, b, c in an if c is not None], act


def correr(nom, P, fe, reg, en, monto, lo, mitad=(), desde="0"):
    global M_
    M_ = M = K.Mundo(nom, P, fe, reg, en, monto, lo, mitad); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe[lo:]])[1:]; res = {}
    with Pool(os.cpu_count()) as p:
        for g in (.4, 1.0):
            X = {v: p.map(cartera_f, [(v, g, ini, 1000 + 12 * s + ini) for ini in range(1, 13) for s in range(6)], chunksize=6) for v in VAR}; b = np.mean([x[0] for x in X["NADA"]], 0)
            for v, z in X.items():
                a = np.array([y for x in z for y in x[2]]) * 100; l = np.mean([x[0] for x in z], 0); d = (l - b) * 25200
                tb = np.array([y for x in X["NADA"] for y in x[2]]) * 100; q = tb[:, 0] <= -8
                f = res[g, v] = {"invertido_pct": r2(np.mean([x[1] for x in z]) * 100, 0), "por_anio": r2(np.expm1(l.mean() * 252) * 100), "contra_NADA_por_anio": [r2(d.mean()), A.rango(d, sem, np.random.default_rng(1))], "anios": len(a), "tocan_8": r2(np.mean(a[:, 0] <= -8) * 100, 1),
                    "cierran_menos8": r2(np.mean(a[:, 1] <= -8) * 100, 1), "cierran_menos5": r2(np.mean(a[:, 1] <= -5) * 100, 1), "peor_anio": r2(a[:, 1].min(), 1), "p5_mediana_p95": [r2(x, 1) for x in np.percentile(a[:, 1], [5, 50, 95])], "en_los_anios_que_NADA_toco_8_cierra_en_promedio": r2(a[q, 1].mean()) if q.any() else None, "frenos_por_corrida": r2(np.mean([x[3] for x in z]), 1)}
                sale(nom, "tope", g, v, f)
    n = res[.4, "NADA"]; sale("VARA", nom, {v: bool(res[.4, v]["cierran_menos8"] < n["cierran_menos8"] and res[.4, v]["contra_NADA_por_anio"][0] >= -.3) for v in VAR if v != "NADA"})
    return {}, {m: {"guia_sirve": False} for m in ("hoy", "sin_perdedoras")}, False


if __name__ == "__main__":
    G.correr = correr; t0 = time.time(); G.main(); print("segundos", round(time.time() - t0))
