"""28/12/2026 (pedido de Clau): la plata que entra y sale de los fondos comunes argentinos, ¿anticipa a las acciones y a los bonos?
SOLO PRUEBA, fuentes públicas (ArgentinaDatos, Yahoo, data912): sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.
Definido ANTES de mirar; no se ajusta.
  Flujo del día (ArgentinaDatos, /fci/mercado/historico) por tipo de fondo, dividido por el patrimonio. Sale de cuotapartes, no del precio.
  Limpieza: se saltean días con menos de 80% de los fondos habituales; el valor de un día se recorta a 6 desvíos robustos de los 120 anteriores.
  flujo20 = suma de 20 ruedas; z = contra las 250 anteriores. El dato de hoy se conoce mañana: se compra al cierre de 2 ruedas después.
  Pares principales: fondos de renta variable -> acciones argentinas en dólares; fondos de renta fija -> bonos soberanos en dólares. Plazos 20 y 60.
  4 intentos. Medida: relación entre z y lo que viene, descontando lo que el precio ya hizo en 20 y 60 ruedas y el S&P.
Vara: en el primer 70% de los años, menos de 1,25% de probabilidad de que sea azar (períodos que no se superponen); recién
  ahí se abre el 30% final, que tiene que dar del mismo signo y al menos la mitad. Lo demás (otros cruces, episodios, hechos) solo informa.
Corregido con series inventadas, ANTES de la primera corrida real: la primera vara (correr el calendario) dejaba pasar ruido 7 veces de 100.
Límites: menos de 7 años y pocos ciclos; bonos desde 09/2021; una relación chica puede existir y no verse. Solo papeles que hoy existen.
"""
import json, os, sys, time
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_flujos as X
PP = X.PP; r2 = X.r2; TIPOS = ("rentaVariable", "rentaFija", "rentaMixta", "mercadoDinero"); P_MAX = .0125
URL = "https://api.argentinadatos.com/v1/finanzas/fci/mercado/historico"


def limpiar(puntos, tipo):
    q = pd.DataFrame([{"fecha": p["fecha"], **p["byType"][tipo]} for p in puntos if tipo in p["byType"]]).drop_duplicates("fecha").set_index("fecha").sort_index()
    q = q[q.conPatrimonio >= .8 * q.conPatrimonio.rolling(20, min_periods=5).median()]; q = q[q.patrimonio > 0]
    t = q.flujoEstimado / q.patrimonio; m = t.rolling(120, min_periods=30).median().shift(1); d = 1.4826 * (t - m).abs().rolling(120, min_periods=30).median().shift(1)
    u = t.clip(m - 6 * d, m + 6 * d); return u.where(d > 0), float(((t - u).abs() > 1e-12).mean())


def zeta(tasa, fechas):
    f = tasa.reindex(fechas).rolling(20, min_periods=15).mean() * 20; b = f.rolling(250, min_periods=180); return ((f - b.mean().shift(20)) / b.std().shift(20)).to_numpy(), f.to_numpy()


def resid(y, W):
    return y - W @ np.linalg.lstsq(W, y, rcond=None)[0]


def p_t(t, gl):
    """probabilidad de dos colas de la t de Student, integrada a mano (sin scipy)."""
    x = np.linspace(-60, 60, 240001); y = (1 + x * x / gl) ** (-(gl + 1) / 2); return float(y[np.abs(x) >= abs(t)].sum() / y.sum())


def relacion(z, I, sp, h, a, b, control=True):
    """relación (parcial) en [a, b) con períodos que NO se superponen: una observación cada h ruedas, promediando los h comienzos posibles."""
    T = len(I); F = np.full(T, np.nan); F[:T - h - 2] = I[h + 2:] / I[2:T - h] - 1
    r = lambda s, n: np.r_[np.full(n, np.nan), s[n:] / s[:-n] - 1]
    C = np.c_[r(I, 20), r(I, 60), r(sp, 20)]; ok = np.isfinite(z) & np.isfinite(F) & np.isfinite(C).all(1); ok[:a] = False; ok[max(a, b - h - 2):] = False
    cs, ts, ns = [], [], []
    for o in range(h):
        k = np.arange(o, T, h); k = k[ok[k]]; n = len(k); g = n - (5 if control else 2)
        if g < 4: continue
        W = np.c_[np.ones(n), C[k]] if control else np.ones((n, 1)); c = float(np.corrcoef(resid(z[k], W), resid(F[k], W))[0, 1]); cs.append(c); ts.append(c * np.sqrt(g / max(1 - c * c, 1e-9))); ns.append(g)
    if len(cs) < h / 2: return None
    return float(np.mean(cs)), p_t(float(np.mean(ts)), float(np.mean(ns))), int(ok.sum())


def examinar(nom, z, I, sp, fechas, principal=True):
    ini = int(np.flatnonzero(np.isfinite(z) & np.isfinite(I))[0]); T = len(I); corte = ini + int((T - ini) * .7)
    for h in (20, 60):
        A = relacion(z, I, sp, h, ini, corte); fila = {"par": nom, "plazo": h}
        if A is None: print("@@", json.dumps({**fila, "sin": "pocos datos"})); continue
        S = relacion(z, I, sp, h, ini, corte, False); fila.update(ruedas=A[2], desde=fechas[ini], corte=fechas[corte], relacion_sola=r2(S[0]), relacion_descontando_precio=r2(A[0]), azar_pct=r2(A[1] * 100))
        if principal:
            if A[1] >= P_MAX: fila["fallo"] = "RECHAZADA: el 30% final sigue cerrado"
            else:
                B = relacion(z, I, sp, h, corte, T); fila.update(final=r2(B[0]) if B else None, fallo="PASA" if B and B[0] * A[0] > 0 and abs(B[0]) >= abs(A[0]) / 2 else "RECHAZADA en el tramo final")
        print("@@", json.dumps(fila, ensure_ascii=False), flush=True)


def episodios(nom, z, I, fechas):
    T = len(I)
    for lado, s in (("ENTRA", 1), ("SALE", -1)):
        d, u = [], -99
        for i in range(T):
            if np.isfinite(z[i]) and s * z[i] >= 1.5 and np.isfinite(I[i]):
                if i - u > 20: d.append(i)
                u = i
        for h in (20, 60):
            q = [i for i in d if i + 2 + h < T]; x = np.array([I[i + 2 + h] / I[i + 2] - 1 for i in q]) * 100; g = (I[h + 2:] / I[2:-h] - 1) * 100; g = g[np.isfinite(g)]
            print("@@", json.dumps({"episodios": nom, "lado": lado, "plazo": h, "casos": len(x), "despues": r2(x.mean()) if len(x) else None, "mediana": r2(np.median(x)) if len(x) else None, "suben": r2((x > 0).mean() * 100) if len(x) else None,
                                            "cualquier_dia": r2(g.mean()), "cualquier_dia_suben": r2((g > 0).mean() * 100), "fechas": [fechas[i] for i in q] if h == 20 else None}, ensure_ascii=False))


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    j = gratis._json(URL); pts = j["puntos"]; print("@@", json.dumps({"fuente": URL, "actualizado": j.get("fechaActualizacion"), "puntos": len(pts), "desde": pts[0]["fecha"], "hasta": pts[-1]["fecha"]}))
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fe = sorted(k for k in cu[cu >= len(acc) * .4].index if k >= "2020-01-02")
    PP.OPC.update(entrada="C", monto=1e5); P, t = PP.panel(acc, fe); V = PP.rol(P["C"] * P["V"], 20, "mean"); P["V"] = np.where(V >= 1e5, P["V"], 0); Ia = X.canasta(P)  # solo papeles líquidos
    from concurrent.futures import ThreadPoolExecutor
    tb = [x + "D" for x in ("AL29", "AL30", "AL35", "AE38", "AL41", "GD29", "GD30", "GD35", "GD38", "GD41", "GD46")]
    with ThreadPoolExecutor(4) as ex: B = {k: X.limpiar_bono(v) for k, v in zip(tb, ex.map(lambda k: gratis.data912_historial("bonds", k), tb)) if len(v) > 500}
    Pb, tkb = PP.panel(B, fe); pri = int(np.flatnonzero(np.isfinite(Pb["C"]).sum(1) >= 5)[0]); Ib = X.canasta(Pb); Ib[:pri] = np.nan
    sp = pd.Series({x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "10y")}); sp = sp.reindex(sorted(set(sp.index) | set(fe))).ffill().reindex(fe).to_numpy(float)
    print("@@", json.dumps({"acciones": len(t), "bonos": len(tkb), "bonos_desde": fe[pri], "ruedas": len(fe), "hasta": fe[-1]})); Z = {}
    for k in TIPOS:
        u, rec = limpiar(pts, k); Z[k], f20 = zeta(u, fe); v = np.flatnonzero(np.isfinite(Z[k])); b = lambda I, n=20: np.r_[np.full(n, np.nan), I[n:] / I[:-n] - 1]
        c = lambda I: r2(pd.Series(Z[k]).corr(pd.Series(b(I)))); print("@@", json.dumps({"tipo": k, "dias": int(u.notna().sum()), "recortados_pct": r2(rec * 100), "z_desde": fe[v[0]], "hoy": fe[v[-1]], "hoy_z": r2(Z[k][v[-1]]), "hoy_flujo20_pct": r2(f20[v[-1]] * 100), "sigue_al_precio_acciones": c(Ia), "sigue_al_precio_bonos": c(Ib)}))
    examinar("renta variable -> acciones", Z["rentaVariable"], Ia, sp, fe); examinar("renta fija -> bonos", Z["rentaFija"], Ib, sp, fe)
    for k, n, I in (("rentaFija", "acciones", Ia), ("mercadoDinero", "acciones", Ia), ("mercadoDinero", "bonos", Ib), ("rentaVariable", "bonos", Ib), ("rentaMixta", "acciones", Ia)): examinar(f"INFORMA {k} -> {n}", Z[k], I, sp, fe, False)
    episodios("renta variable -> acciones", Z["rentaVariable"], Ia, fe); episodios("renta fija -> bonos", Z["rentaFija"], Ib, fe)
    for k, I in (("rentaVariable", Ia), ("rentaFija", Ib)):
        u = limpiar(pts, k)[0].reindex(fe).rolling(10, min_periods=7).mean().to_numpy(); xs = []
        for f, s, txt in X.HECHOS:
            i = next((q for q, v in enumerate(fe) if v >= f), None)
            if i is None or i < 130 or not np.isfinite(u[i - 1]): continue
            w = u[max(0, i - 251):i]; w = w[np.isfinite(w)]; xs.append(float(np.mean(s * w <= s * u[i - 1]) * 100)); print("@@", json.dumps({"hecho": txt, "fondos": k, "fecha": fe[i], "signo": s, "previo_percentil": r2(xs[-1])}, ensure_ascii=False))
        print("@@", json.dumps({"hechos": len(xs), "fondos": k, "percentil_previo_promedio": r2(np.mean(xs)), "azar_es": 50, "error": r2(28.9 / len(xs) ** .5)}))


def inventado(ventaja, n):
    pasa, cs = {20: 0, 60: 0}, {20: [], 60: []}
    for s in range(n):
        R = np.random.default_rng(s); T = 1700; e = R.normal(0, 1, T); f = np.zeros(T)
        for t in range(1, T): f[t] = .97 * f[t - 1] + e[t] * .24
        r = .02 * R.normal(0, 1, T) + .3 * .02 * e  # la sorpresa del flujo acompaña al precio del día, sin anticipar
        r[2:] += ventaja * f[:-2]
        I = np.cumprod(1 + r); sp = np.cumprod(1 + R.normal(.0004, .01, T)); fe = [x.date().isoformat() for x in pd.bdate_range("2020-01-02", periods=T)]
        z, _ = zeta(pd.Series(f + R.normal(0, .5, T), index=fe), fe); ini = int(np.flatnonzero(np.isfinite(z))[0]); c = ini + int((T - ini) * .7)
        for h in (20, 60): A = relacion(z, I, sp, h, ini, c); pasa[h] += A[1] < P_MAX; cs[h].append(A[0])
    print(f"ventaja {ventaja} por rueda: superan el primer tramo {pasa} de {n}; relación típica", {h: r2(np.mean(v)) for h, v in cs.items()})


if __name__ == "__main__":
    t0 = time.time(); inventado(float(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 1 else main(); print("segundos", round(time.time() - t0))
