"""28/12/2026 (pedido de Clau): ¿se puede detectar con la historia cuándo ENTRA y cuándo SALE plata grande, y sirve para comprar o vender?
SOLO PRUEBA, fuentes públicas (Yahoo, data912, argentinadatos, Google News): sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.
Distinto de lo ya descartado (clímax, pocket pivot, quiebre con volumen: un solo día): acá el flujo se acumula 20 ruedas.

Definido ANTES de mirar; no se ajusta.
  Nadie publica quién compra: el flujo se ESTIMA. Cada día se reparte la plata operada entre compras y ventas según cuánto se movió el precio
    para su volatilidad normal (clasificación por volumen de Easley, López de Prado y O'Hara): neto = plata x (2 N(retorno / desvío de 60 ruedas) - 1).
  flujo20 = neto de 20 ruedas / plata de 20 ruedas. z = contra las 250 ruedas anteriores del mismo papel. giro = plata de 20 ruedas / la de las 100 anteriores.
  ENTRA = z >= 1,5 y giro >= 1,25.   SALE = z <= -1,5 y giro >= 1,25.
  ENTRA_CALLADO / SALE_CALLADO = |z| >= 1 en esa dirección, giro >= 1,5 y precio que se movió menos de 5% en 20 ruedas.
  Plazos 20 y 60. Un caso por papel cada 20 ruedas. Compra o venta al día siguiente (EE.UU. apertura; argentinas cierre y US$ 100.000/día).
Vara: contra papeles del MISMO día con suba de 20 ruedas parecida (5 puntos) y volatilidad parecida, sin señal. Así se mide si el flujo dice algo
  que el precio no dice. Árbitro (del artículo de @imryven): 16 intentos (4 señales x 2 plazos x 2 grupos), así que se exige t >= 2,95 en el primer 70%
  de los años; recién ahí se abre el 30% final, que tiene que dar del mismo lado y al menos la mitad. ENTRA tiene que ganar 1,2 puntos o más (comisión).
País: lo mismo con la suma de todas las acciones argentinas y la de los bonos en dólares, contra cualquier fecha (corriendo el calendario).
  "propia" = salida o entrada con el S&P entre -4% y +4% en 20 ruedas; "mundial" = con el S&P moviéndose más que eso en el mismo sentido.
Noticias: 18 hechos con fecha y signo fijados de antemano: ¿el flujo de las 10 ruedas ANTERIORES ya iba para ese lado? Contra fechas al azar.
Límites: solo papeles que hoy existen; bonos en dólares desde 09/2021; en CEDEARs se mide el papel de EE.UU., no la plata en Buenos Aires.
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from math import erf

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

T_MIN, COSTO, INI = 2.95, 1.2, 330
Phi = np.vectorize(lambda x: .5 * (1 + erf(x / 2 ** .5)), otypes=[float])
r2 = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 2)
HECHOS = [("2018-05-08", -1, "Macri anuncia que va al FMI"), ("2018-06-21", 1, "MSCI sube a Argentina a emergente"), ("2018-08-30", -1, "corrida del peso, tasa al 60%"),
          ("2019-08-12", -1, "PASO: gana Fernández"), ("2020-03-09", -1, "COVID y derrumbe del petróleo"), ("2020-08-04", 1, "acuerdo con los bonistas"),
          ("2021-06-25", -1, "MSCI baja a Argentina a standalone"), ("2022-07-04", -1, "renuncia Guzmán"), ("2023-08-14", -1, "PASO: gana Milei, devaluación"),
          ("2023-10-23", -1, "primera vuelta: Massa adelante"), ("2023-11-21", 1, "Milei presidente"), ("2025-04-14", 1, "salida del cepo y FMI"),
          ("2025-09-08", -1, "derrota oficialista en Buenos Aires"), ("2025-09-22", 1, "apoyo del Tesoro de EE.UU."), ("2025-10-27", 1, "gana el oficialismo la legislativa"),
          ("2024-08-05", -1, "susto global por el yen"), ("2026-05-06", 1, "Fitch sube la nota"), ("2026-06-11", 1, "S&P sube la nota")]


def neto(C, V):
    r = np.log(C / atras(C, 1)); s = atras(rol(r, 60, "std"), 1); D = C * V
    with np.errstate(all="ignore"):
        q = np.where((s > 0) & np.isfinite(r), r / np.where(s > 0, s, 1), 0)
    return D * (2 * Phi(q) - 1), D, s


def medidas(N, D):
    n20, d20 = rol(N, 20, "sum"), rol(D, 20, "sum")
    with np.errstate(all="ignore"):
        f = np.where(d20 > 0, n20 / np.where(d20 > 0, d20, 1), np.nan)
        z = (f - atras(rol(f, 250, "mean"), 20)) / atras(rol(f, 250, "std"), 20)
        g = (d20 / 20) / atras(rol(D, 100, "mean"), 20)
    return f, z, g


def senales(P):
    N, D, s = neto(P["C"], P["V"]); f, z, g = medidas(N, D); r20 = P["C"] / atras(P["C"], 20) - 1
    with np.errstate(all="ignore"):
        S = {"ENTRA": (z >= 1.5) & (g >= 1.25), "SALE": (z <= -1.5) & (g >= 1.25),
             "ENTRA_CALLADO": (z >= 1) & (g >= 1.5) & (abs(r20) < .05), "SALE_CALLADO": (z <= -1) & (g >= 1.5) & (abs(r20) < .05)}
    for a in S.values(): a[:INI] = False
    return S, {"N": N, "D": D, "z": z, "g": g, "r20": r20, "s": s, "f": f}


def contra(d, j, F, M, r20, s):
    out = np.full(len(d), np.nan)
    for n, (a, b) in enumerate(zip(d, j)):
        with np.errstate(all="ignore"):
            q = s[a] / s[a, b]; m = M[a] & np.isfinite(F[a]) & (abs(r20[a] - r20[a, b]) <= .05) & (q > .5) & (q < 2)
        m[b] = False
        if m.sum() >= 3: out[n] = F[a, b] - F[a, m].mean()
    return out


def resumen(x, bloque):
    """promedio y t con error por bloques de calendario (los casos de una misma época no son independientes)."""
    u, inv = np.unique(bloque, return_inverse=True); k = len(u); m = x.mean()
    if k < 8: return m, np.nan
    e = np.bincount(inv, x - m); se = np.sqrt(k / (k - 1) * (e ** 2).sum()) / len(x)
    return m, m / se


def examinar(grupo, P, fechas):
    S, z = senales(P); T = len(fechas); corte = INI + int((T - INI) * .7)
    alguna = pd.DataFrame(np.any(list(S.values()), 0).astype(float)).rolling(20, min_periods=1).max().to_numpy() > 0
    R = np.random.default_rng(28); F20 = PP.futuro(P, 20); libre = ~alguna; libre[:INI] = False
    with np.errstate(all="ignore"):
        S["testigo_azar"] = libre & (R.random(F20.shape) < .01); S["testigo_tramposa"] = libre & (F20 > 3) & (R.random(F20.shape) < .01)
    filas = []
    for nom, s in S.items():
        for h in ((20,) if nom.startswith("testigo") else (20, 60)):
            F = PP.futuro(P, h); d, j = unicas(s, F, 20); fila = {"grupo": grupo, "senal": nom, "plazo": h, "casos": len(d)}
            if len(d) < 40: filas.append({**fila, "fallo": "pocos casos"}); continue
            f = F[d, j]; x = contra(d, j, F, libre, z["r20"], z["s"]); ok = np.isfinite(x); a, b = ok & (d < corte - h), ok & (d >= corte)
            bl = np.array([fechas[i][:7] if h == 20 else f"{fechas[i][:4]}q{(int(fechas[i][5:7]) - 1) // 3}" for i in d]); sg = -1 if nom.startswith("SALE") else 1
            m1, t1 = resumen(x[a], bl[a]) if a.sum() >= 30 else (np.nan, np.nan); fila.update(papeles=len(set(j)), despues=r2(f.mean()), mediana=r2(np.median(f)), suben=r2((f > 0).mean() * 100),
                        cualquier_dia=r2(np.nanmean(F[INI:])), comparables=int(ok.sum()), aprende=r2(m1), t=r2(t1))
            if not (sg * t1 >= T_MIN): fila["fallo"] = "RECHAZADA: el 30% final sigue cerrado"
            else:
                m2, t2 = resumen(x[b], bl[b]); util = sg * m2 >= (COSTO if sg > 0 else 0)
                fila.update(final=r2(m2), t_final=r2(t2), fallo="PASA" if sg * m2 >= sg * m1 / 2 and util else "RECHAZADA en el tramo final" if sg * m2 < sg * m1 / 2 else "existe pero no paga la comisión")
            filas.append(fila)
    for f in filas: print("@@", json.dumps(f, ensure_ascii=False), flush=True)
    return S, z


def canasta(P):
    r = P["C"] / atras(P["C"], 1) - 1; ok = np.isfinite(r) & (P["V"] > 0)
    return np.cumprod(1 + np.where(ok.any(1), np.where(ok, np.clip(r, -.6, .6), 0).sum(1) / np.maximum(ok.sum(1), 1), 0))


def pais(nom, P, fechas, ctx):
    """flujo de todo el grupo junto. El neto se calcula con el movimiento de la canasta, papel por papel sumado en plata."""
    N, D, _ = neto(P["C"], P["V"]); n, d = np.nansum(N, 1)[:, None], np.nansum(D, 1)[:, None]
    f, z, g = medidas(n, d); z, g, f = z[:, 0], g[:, 0], f[:, 0]; I = canasta(P); T = len(I); ini = min(INI, T // 4)
    F = {h: np.r_[(I[h + 1:] / I[1:-h] - 1) * 100, np.full(h + 1, np.nan)] for h in (20, 60)}
    al = lambda s, k: np.array([s.get(x, np.nan) for x in fechas], float) if not k else None
    sp, rp = (pd.Series(al(ctx[k], 0)).ffill().to_numpy() for k in ("spy", "rp")); s20 = np.r_[np.full(20, np.nan), sp[20:] / sp[:-20] - 1] * 100
    b20 = np.r_[np.full(20, np.nan), I[20:] / I[:-20] - 1] * 100
    print("@@", json.dumps({"pais": nom, "desde": fechas[0], "hasta": fechas[-1], "hoy_z": r2(z[-1]), "hoy_giro": r2(g[-1]), "hoy_flujo_pct": r2(f[-1] * 100), "canasta20": r2(b20[-1]), "sp20": r2(s20[-1]), "riesgo": r2(rp[-1])}, ensure_ascii=False))
    eps = []
    for lado, m in (("ENTRA", z >= 1.5), ("SALE", z <= -1.5)):
        dias, ult = [], -99
        for i in range(ini, T):
            if m[i]:
                if i - ult > 20: dias.append(i)
                ult = i
        sg = 1 if lado == "ENTRA" else -1
        clase = ["sin S&P" if not np.isfinite(s20[i]) else "mundial" if sg * s20[i] > 4 else "propia" for i in dias]
        for h in (20, 60):
            G = F[h][ini:]; tt = len(G) - h - 1
            for c in ("todas", "propia", "mundial"):
                q = np.array([i - ini for i, k in zip(dias, clase) if c in ("todas", k) and i - ini < tt], int)
                if len(q) < 5: print("@@", json.dumps({"pais": nom, "lado": lado, "clase": c, "plazo": h, "casos": len(q), "sin": "pocos"}, ensure_ascii=False)); continue
                real = G[q].mean(); nulo = np.array([G[(q + k) % tt].mean() for k in range(1, tt)])
                print("@@", json.dumps({"pais": nom, "lado": lado, "clase": c, "plazo": h, "casos": len(q), "despues": r2(real), "mediana": r2(np.median(G[q])), "suben": r2((G[q] > 0).mean() * 100), "cualquier_dia": r2(np.nanmean(G[:tt])),
                                        "azar_mejor_pct": r2((nulo >= real).mean() * 100)}, ensure_ascii=False))
        for i, k in zip(dias, clase):
            eps.append({"pais": nom, "lado": lado, "fecha": fechas[i], "z": r2(z[i]), "clase": k, "canasta_20_antes": r2(b20[i]), "sp_20_antes": r2(s20[i]), "riesgo": r2(rp[i]), "riesgo_20_antes": r2(rp[i - 20]),
                        "canasta_20_despues": r2(F[20][i]), "canasta_60_despues": r2(F[60][i])})
    # ¿el flujo adelanta? correlación con lo que viene, y cuánto queda al descontar el precio
    ok = np.arange(ini, T - 61, 5); a = pd.DataFrame({"z": z[ok], "b20": b20[ok], "s20": s20[ok], "F20": F[20][ok], "F60": F[60][ok], "rp20": [rp[i + 20] / rp[i] - 1 if np.isfinite(rp[i]) else 0. for i in ok]}).dropna()
    par = lambda x, y, c: np.corrcoef(*(v - np.c_[np.ones(len(a)), a[c]] @ np.linalg.lstsq(np.c_[np.ones(len(a)), a[c]], v, rcond=None)[0] for v in (a[x].to_numpy(), a[y].to_numpy())))[0, 1]
    print("@@", json.dumps({"pais": nom, "correlacion_z": {k: r2(a["z"].corr(a[k])) for k in ("b20", "F20", "F60", "rp20")}, "descontando_precio_y_sp": {k: r2(par("z", k, ["b20", "s20"])) for k in ("F20", "F60", "rp20")}, "muestras": len(a)}))
    # hechos: neto de las 10 ruedas anteriores y del día, en el sentido de la noticia
    dia = n[:, 0] / np.maximum(rol(d, 20, "mean")[:, 0], 1e-9); an = np.array([np.nan] * 10 + [dia[i - 10:i].mean() for i in range(10, T)]); base = an[ini:]; x = []
    for fe, s, txt in HECHOS:
        i = next((k for k, v in enumerate(fechas) if v >= fe), None)
        if i is None or i < 90: continue
        pct = np.nanmean(s * base <= s * an[i]) * 100; x.append(pct)
        print("@@", json.dumps({"pais": nom, "hecho": txt, "fecha": fechas[i], "signo": s, "previo_percentil": r2(pct), "canasta_10_antes": r2((I[i - 1] / I[i - 11] - 1) * 100), "canasta_dia": r2((I[i] / I[i - 1] - 1) * 100), "canasta_20_despues": r2(F[20][i])}, ensure_ascii=False))
    x = np.array(x); print("@@", json.dumps({"pais": nom, "hechos": len(x), "percentil_previo_promedio": r2(x.mean()), "azar_es": 50, "error": r2(28.9 / len(x) ** .5)}))
    return eps


def titulares(eps):
    """noticias publicadas alrededor de cada episodio (Google News con fechas)."""
    import feedparser
    from urllib.parse import quote_plus
    from mesa.datos.gratis import _S, _UA
    for e in eps:
        f = pd.Timestamp(e["fecha"]); a, b = (f - pd.Timedelta(days=21)).date(), (f + pd.Timedelta(days=1)).date(); t = []
        for q in ("Merval bonos riesgo país acciones argentinas", "mercados Wall Street Fed S&P 500"):
            try:
                r = _S.get(f"https://news.google.com/rss/search?q={quote_plus(f'{q} after:{a} before:{b}')}&hl=es-419&gl=AR&ceid=AR:es-419", timeout=25, headers=_UA)
                t += [x.title[:130] for x in feedparser.parse(r.content).entries[:4]]
            except Exception as ex: t.append(type(ex).__name__)
            time.sleep(1)
        print("@@", json.dumps({**e, "titulares": t}, ensure_ascii=False), flush=True)


def limpiar_bono(v):
    c = np.array([x["cierre"] for x in v], float); k = np.ones(len(v))
    for i in range(1, len(v) - 1):  # dato roto de un solo día: cae (o salta) 8% o más y al otro día lo devuelve casi entero
        a, b = c[i] / c[i - 1] - 1, c[i + 1] / c[i] - 1
        if abs(a) > .08 and a * b < 0 and abs(c[i + 1] / c[i - 1] - 1) < abs(a) / 3: c[i] = (c[i - 1] * c[i + 1]) ** .5
    g = {}
    for i in range(1, len(v)):  # corte de renta y amortización: 5 al 12 de enero y julio
        f = v[i]["fecha"]
        if f[5:7] in ("01", "07") and "05" <= f[8:] <= "12": g.setdefault(f[:7], []).append(i)
    for ii in g.values():
        i = min(ii, key=lambda q: c[q] / c[q - 1])
        if c[i] / c[i - 1] < .995: k[:i] *= c[i] / c[i - 1]
    c = c * k
    return [{"fecha": x["fecha"], "o": y, "h": y, "l": y, "c": y, "v": x["volumen"] or 0} for x, y in zip(v, c)]


def actuales(grupo, tks, z, P):
    i = len(z["z"]) - 1; q = z["z"][i]; g = z["g"][i]; r = z["r20"][i] * 100
    pl = rol(z["D"], 20, "mean")[i]
    o = [k for k in np.argsort(-np.nan_to_num(q, nan=-99)) if np.isfinite(q[k]) and (grupo != "acciones" or pl[k] >= 1e5)]
    print("@@", json.dumps({"hoy": grupo, "papeles": {tks[k]: [r2(q[k]), r2(g[k]), r2(r[k])] for k in o}}, ensure_ascii=False))


def bajar_ced():
    """Yahoo a veces corta: se reintenta lo que falta y, si no llega a 200 papeles, se frena en vez de medir con pocos."""
    falta, ser = PP.universo("cedears"), {}
    for espera in (0, 60, 120, 240):
        time.sleep(espera); ser.update(PP.bajar(falta)); falta = [t for t in falta if t not in ser]
        if len(ser) >= 290: break
    if len(ser) < 200: raise SystemExit(f"solo {len(ser)} CEDEARs: no se mide")
    return ser


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    spy = gratis.yahoo_ohlcv("SPY", "10y"); acc, _, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10)
    ctx = {"spy": {x["fecha"]: x["c"] for x in spy}, "rp": rp}
    cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    PP.OPC.update(entrada="C", monto=1e5); P, tks = PP.panel(acc, fa)
    print("@@", json.dumps({"grupo": "acciones", "papeles": len(tks), "desde": fa[0], "hasta": fa[-1]})); _, z = examinar("acciones", P, fa); actuales("acciones", tks, z, P); eps = pais("acciones", P, fa, ctx)
    tb = [t + "D" for t in ("AL29", "AL30", "AL35", "AE38", "AL41", "GD29", "GD30", "GD35", "GD38", "GD41", "GD46")]
    with ThreadPoolExecutor(4) as ex: B = {t: limpiar_bono(v) for t, v in zip(tb, ex.map(lambda t: gratis.data912_historial("bonds", t), tb)) if len(v) > 500}
    cu = pd.Series([x["fecha"] for f in B.values() for x in f]).value_counts(); fb = sorted(cu[cu >= len(B) * .5].index)
    Pb, tkb = PP.panel(B, fb); _, zb = senales(Pb); actuales("bonos", tkb, zb, Pb); eps += pais("bonos", Pb, fb, ctx)
    ser = bajar_ced(); fc = [x["fecha"] for x in spy]; PP.OPC.update(entrada="O", monto=0.0); Pc, tkc = PP.panel(ser, fc)
    print("@@", json.dumps({"grupo": "cedears", "papeles": len(tkc), "desde": fc[0], "hasta": fc[-1]})); _, zc = examinar("cedears", Pc, fc); actuales("cedears", tkc, zc, Pc)
    titulares(eps)


def inventado(ventaja, semilla):
    """juez probado en los dos sentidos: ruido puro (no tiene que pasar nada) y con flujo que de verdad empuja el precio después."""
    R = np.random.default_rng(semilla); T, K = 2500, 150; m = R.normal(0, .008, T)
    e = R.normal(0, 1, (T, K)); V = np.exp(R.normal(0, .3, (T, K))); r = np.zeros((T, K))
    fl = np.zeros((T, K)); on = np.zeros(K)
    for t in range(1, T):
        on = np.where((on <= 0) & (R.random(K) < .004), 80, on - 1); act = on > 55
        V[t] *= np.where(act, 2.2, 1); fl[t] = act
        r[t] = m[t] + .018 * e[t] + (np.where(act, .009, 0) * (R.random(K) < .7) + ventaja * ((on > 0) & (on <= 55)) if ventaja else 0)  # ruido: volumen que sube sin ninguna tendencia
    C = 100 * np.exp(np.cumsum(r, 0)); O = np.vstack([C[:1], C[:-1]]); P = {"O": O, "H": np.maximum(O, C), "L": np.minimum(O, C), "C": C, "V": V * 1e6}
    f = [x.date().isoformat() for x in pd.bdate_range("2016-01-04", periods=T)]; PP.OPC.update(entrada="O", monto=0.0); examinar(f"inventado_{ventaja}_{semilla}", P, f)


if __name__ == "__main__":
    t0 = time.time()
    if len(sys.argv) > 1: inventado(float(sys.argv[1]), int(sys.argv[2]))
    else: main()
    print("segundos", round(time.time() - t0))
