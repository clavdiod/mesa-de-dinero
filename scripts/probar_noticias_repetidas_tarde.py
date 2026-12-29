"""29/12/2026 (Clau, de un tweet con 6 prompts): dos ideas para las noticias de cada papel. SOLO PRUEBA, no toca la mesa.

1 REPETIDAS: contar hechos y no titulares. Hoy senal_papel suma +0,08 de fuerza por titular, aunque cinco diarios cuenten lo mismo.
2 TARDE: si el precio ya se había movido para ese lado antes de la noticia, la noticia no debería sumar.

Cómo se arma (definido ANTES de mirar resultados):
- Papeles: argentinas y CEDEARs que la mesa sigue. Días de rueda al azar de 2019 a 2026, en orden al azar (si se corta, no hay sesgo).
- Cada día se lee lo que la mesa habría visto: titulares de las 72 h previas a las 15 h de Argentina, los 12 primeros válidos, con
  mundo.signo y la misma cuenta de fuerza de mundo.senal_papel.
- Resultado: de la apertura siguiente al cierre de 5 y 20 ruedas, contra el índice (SPY o Merval), con el signo de la señal.
- Mismo hecho: misma dirección y (títulos con 30% o más de palabras en común, o misma palabra clave con menos de 36 h de diferencia).
- Tarde A ("antes"): 3 ruedas previas al primer titular, contra el índice, 1 desvío o más para el lado de la noticia.
- Tarde B ("ya corrió"): desde el cierre previo al primer titular hasta el cierre del día, 1,5 desvíos o más para ese lado.
  Desvío: el de 60 ruedas anteriores del propio papel contra el índice, llevado a la cantidad de ruedas.
Vara (horizonte principal 20 ruedas; 5 ruedas informa; rangos por sorteo de meses enteros):
- 1 pasa si, entre las señales con varios titulares, las que traen 2 hechos o más rinden más que las que repiten uno solo, con el cero
  afuera del rango 95% y el mismo signo en los dos mercados. El rendimiento pesado por fuerza (nueva contra vieja) solo informa: en el
  ensayo con datos inventados no detectaba ni un efecto de 3 puntos (cambiado antes de correr con datos reales).
- 2 pasa (A o B) si las buenas noticias "tarde" rinden menos que las frescas con el cero afuera del rango 97,5% (son dos variantes), con el
  mismo signo en los dos mercados.
Límites: papeles que hoy existen; Google no devuelve todos los titulares viejos y elige cuáles; precios diarios (dentro del día no se sabe
si fue primero el precio o la noticia); sin costos (son iguales en los dos lados de cada comparación).
Segunda corrida (29/12, mismas reglas y vara): la primera quedó sin argentinas (Yahoo ya no da el Merval) y Google cortó en 2.279 lecturas.
Ahora se leen SOLO argentinas, más despacio, contra el promedio simple de los 22 papeles, y se suman los CEDEARs ya leídos."""
import bisect, collections, random, re, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote_plus
import feedparser, numpy as np, requests
from mesa.agentes import mundo as M
from mesa.datos import gratis
from mesa.datos.gratis import _limpiar

ARG = {"METR": "Metrogas", "YPFD": "YPF", "PAMP": "Pampa Energía", "GGAL": "Banco Galicia", "BMA": "Banco Macro", "BBAR": "BBVA Argentina",
       "TECO2": "Telecom Argentina", "EDN": "Edenor", "CEPU": "Central Puerto", "TGSU2": "Transportadora de Gas del Sur",
       "TGNO4": "Transportadora de Gas del Norte", "TRAN": "Transener", "ALUA": "Aluar", "TXAR": "Ternium", "LOMA": "Loma Negra",
       "CRES": "Cresud", "IRSA": "IRSA", "MIRG": "Mirgor", "SUPV": "Supervielle", "MOLI": "Molinos", "LEDE": "Ledesma",
       "COME": "Comercial del Plata"}
EN = {k: v[0] for k, v in M.EMPRESAS_CEDEAR.items() if k not in ("DESP", "HMY", "V", "GOLD", "C", "VALE")}  # GOLD cambió de dueño
UA = gratis._UA  # el mismo que usa la mesa
DESDE, POR_PAPEL, TOPE_SEG = date(2019, 1, 2), 90, 45 * 60
VACIAS = set("the a an of to in on for and or as at by is its with from after over says said will be are new stock stocks shares share inc "
             "de la el los las un una en por para con del al que se su sus y o es lo mas como tras sobre ante".split())
estado = collections.Counter()


def precio(s):
    v = [x for x in gratis.yahoo_ohlcv(s, "10y") if x.get("o") and x.get("c")]
    return ([x["fecha"] for x in v], [x["o"] for x in v], [x["c"] for x in v]) if v else ([], [], [])


def titulares(tk, nombre, dia, ing):
    """Los de las 72 h previas a las 18 UTC del día: [(cuando, título sin el medio)], los 12 primeros válidos."""
    d = date.fromisoformat(dia)
    q = f'"{nombre}" OR "{tk} stock"' if ing else f'"{nombre}"'
    loc = "&hl=en-US&gl=US&ceid=US:en" if ing else "&hl=es-419&gl=AR&ceid=AR:es-419"
    url = "https://news.google.com/rss/search?q=" + quote_plus(f"{q} after:{d - timedelta(4)} before:{d + timedelta(1)}") + loc
    if estado["bloqueo"] >= 25: return None  # Google pidió parar: no se insiste
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=25)
        except Exception:
            estado["sin respuesta"] += 1; time.sleep(5); continue
        estado[r.status_code] += 1
        if r.status_code == 200:
            break
        estado["bloqueo"] += 1; time.sleep(20 * (i + 1))
    else:
        return None
    fin = datetime(d.year, d.month, d.day, 18, tzinfo=timezone.utc)
    out, vistos = [], set()
    for e in feedparser.parse(r.content).entries:
        if not e.get("published_parsed"): continue
        f, t = datetime(*e.published_parsed[:6], tzinfo=timezone.utc), _limpiar(e.get("title", ""))
        if not fin - timedelta(hours=72) <= f <= fin or t.lower() in vistos: continue
        vistos.add(t.lower())
        corto = t.rsplit(" - ", 1)[0]
        if len(vistos) <= 25 and nombre.lower() in corto.lower() and not M._BASURA.search(t): out.append((f, corto))
    return out[:12]


def palabras(t, nombre):
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    n = "".join(c for c in unicodedata.normalize("NFD", nombre.lower()) if unicodedata.category(c) != "Mn")
    return {w for w in re.findall(r"[a-z0-9]{2,}", t) if w not in VACIAS and w not in n.split()}


def hechos(xs, nombre):
    """Agrupa titulares del mismo signo que cuentan lo mismo. xs: [(cuando, título, motivo, valor)]."""
    gs = []
    for x in xs:
        p = palabras(x[1], nombre)
        junta = [g for g in gs if any((len(p & q) / max(1, len(p | q)) >= 0.30) or
                                      (x[2].lower() == y[2].lower() and abs((x[0] - y[0]).total_seconds()) < 36 * 3600) for y, q in g)]
        nuevo = [(x, p)] + [z for g in junta for z in g]
        gs = [g for g in gs if g not in junta] + [nuevo]
    return [[z[0] for z in g] for g in gs]


def fuerza(neto): return min(0.6, 0.25 + 0.08 * (abs(neto) - 1)) if abs(neto) >= 1 else 0.0


def analizar(tits, nombre):
    con = []
    for f, t in tits:
        s, m = M.signo(t)
        if s: con.append((f, t, m, s * (0.5 if M.RUMOR.search(t) else 1)))
    neto = sum(c[3] for c in con)
    if abs(neto) < 1: return None
    d = 1 if neto > 0 else -1
    pos, neg = hechos([c for c in con if c[3] > 0], nombre), hechos([c for c in con if c[3] < 0], nombre)
    nuevo = sum(max(x[3] for x in g) for g in pos) + sum(min(x[3] for x in g) for g in neg)
    fav = pos if d > 0 else neg
    return {"dir": d, "tit": sum(1 for c in con if c[3] * d > 0), "hechos": len(fav), "neto": neto, "nuevo": nuevo,
            "f_vieja": fuerza(neto), "f_nueva": fuerza(nuevo) * (1 if nuevo * d > 0 else 0),
            "primero": min(x[0] for g in fav for x in g), "grupos": fav}


def medir(P, IX, dia, a):
    """Rendimientos con signo y movimientos previos, contra el índice."""
    fs, os_, cs, ks_o, ks_c = P
    i = bisect.bisect_left(fs, dia)
    if i >= len(fs) or fs[i] != dia or i < 70 or i + 21 >= len(fs): return None
    lr = np.diff(np.log(cs[i - 70:i + 1])) - np.diff(np.log(ks_c[i - 70:i + 1]))  # lr[k] = rueda i-69+k
    # el primer titular publicado después del cierre (21 UTC) cuenta para la rueda siguiente
    f = a["primero"]; dd = f.date() + (timedelta(1) if f.hour >= 21 else timedelta(0))
    j = min(bisect.bisect_left(fs, dd.isoformat()), i)
    sd = np.std(lr[:60])
    if not sd > 0: return None
    rel = lambda x, y: float(np.log(cs[y] / cs[x]) - np.log(ks_c[y] / ks_c[x]))  # cierre x -> cierre y
    r = {n: a["dir"] * ((cs[i + n] / os_[i + 1]) / (ks_c[i + n] / ks_o[i + 1]) - 1) * 100 for n in (5, 20)}
    return {"r5": r[5], "r20": r[20], "A": a["dir"] * rel(j - 4, j - 1) / (sd * 3 ** .5), "B": a["dir"] * rel(j - 1, i) / (sd * (i - j + 1) ** .5)}


def alinear(p, ix):
    pos = {f: n for n, f in enumerate(ix[0])}
    v = [(f, o, c, ix[1][pos[f]], ix[2][pos[f]]) for f, o, c in zip(*p) if f in pos]
    return tuple(map(list, zip(*v))) if len(v) > 200 else None


def indice_grupo(ps):
    """Promedio simple de lo que hizo cada papel, partido en noche (cierre a apertura) y rueda (apertura a cierre)."""
    no, ru = collections.defaultdict(list), collections.defaultdict(list)
    for fs, os_, cs in ps:
        for i in range(1, len(fs)):
            a, b = np.log(os_[i] / cs[i - 1]), np.log(cs[i] / os_[i])
            if abs(a) < .4 and abs(b) < .4: no[fs[i]].append(a); ru[fs[i]].append(b)
    n, F, O, C = 0.0, [], [], []
    for f in sorted(no):
        if len(no[f]) < 8: continue
        o = n + np.mean(no[f]); n = o + np.mean(ru[f])
        F.append(f); O.append(float(np.exp(o))); C.append(float(np.exp(n)))
    return F, O, C


def rango(filas, fn, conf=95, n=3000):
    """Sorteo de meses enteros: las noticias del mismo mes se parecen."""
    g = collections.defaultdict(list)
    for x in filas: g[x["dia"][:7]].append(x)
    ms, R, o = list(g), np.random.default_rng(7), []
    for _ in range(n):
        v = fn([x for m in R.integers(0, len(ms), len(ms)) for x in g[ms[m]]])
        if v is not None: o.append(v)
    q = (100 - conf) / 2
    return tuple(np.percentile(o, [q, 100 - q])) if len(o) > n / 2 else (float("nan"),) * 2


media = lambda xs, k: float(np.mean([x[k] for x in xs])) if xs else None
def pesado(xs, k):
    a, b = sum(x["f_nueva"] for x in xs), sum(x["f_vieja"] for x in xs)
    return None if not a or not b else sum(x["f_nueva"] * x[k] for x in xs) / a - sum(x["f_vieja"] * x[k] for x in xs) / b
def dif(xs, k, var, u):
    t, f = [x[k] for x in xs if x[var] >= u], [x[k] for x in xs if x[var] < u]
    return float(np.mean(t) - np.mean(f)) if len(t) >= 5 and len(f) >= 5 else None
def dif_hechos(xs, k):
    a, b = [x[k] for x in xs if x["tit"] > 1 and x["hechos"] > 1], [x[k] for x in xs if x["tit"] > 1 and x["hechos"] == 1]
    return float(np.mean(a) - np.mean(b)) if len(a) >= 5 and len(b) >= 5 else None
fmt = lambda v, r: "pocos" if v is None else f"{v:+.2f} [{r[0]:+.2f};{r[1]:+.2f}]"


def informe(S):
    MK = (("TODO", S), ("CEDEARs", [x for x in S if x["m"] == "C"]), ("Argentinas", [x for x in S if x["m"] == "A"]))
    print(f"\n== 0 ¿LA NOTICIA SIRVE? % contra el índice, con el signo de la señal [95%]")
    for n, xs in MK:
        for d, dn in ((1, "buenas"), (-1, "malas")):
            ys = [x for x in xs if x["dir"] == d]
            if len(ys) >= 20: print(f"{n} {dn} n={len(ys)}: " + " | ".join(f"{h} ruedas {fmt(media(ys, k), rango(ys, lambda z: media(z, k)))}" for h, k in ((5, "r5"), (20, "r20"))))
    print("\n== 1 REPETIDAS")
    res1 = {}
    for n, xs in MK:
        if len(xs) < 40: print(n, "pocos", len(xs)); continue
        inf = [x for x in xs if x["tit"] > x["hechos"]]
        print(f"{n} n={len(xs)}: con titulares repetidos {len(inf) / len(xs) * 100:.0f}% | fuerza media vieja {media(xs, 'f_vieja'):.3f} nueva {media(xs, 'f_nueva'):.3f}")
        for g, ys in (("1 titular", [x for x in xs if x["tit"] == 1]), ("varios titulares, 1 solo hecho", [x for x in xs if x["tit"] > 1 and x["hechos"] == 1]),
                      ("2 hechos o más", [x for x in xs if x["hechos"] >= 2])):
            if len(ys) >= 15: print(f"   {g} n={len(ys)}: " + " | ".join(f"{h}: {fmt(media(ys, k), rango(ys, lambda z: media(z, k)))}" for h, k in ((5, "r5"), (20, "r20"))))
        for h, k in ((5, "r5"), (20, "r20")):
            v = dif_hechos(xs, k); r = rango(xs, lambda z: dif_hechos(z, k)) if v is not None else None
            res1[n, h] = (v, r); print(f"   DECIDE 2 hechos o más menos 1 hecho repetido, {h} ruedas: {fmt(v, r)}")
            v, r = pesado(xs, k), rango(xs, lambda z: pesado(z, k)); print(f"   fuerza nueva menos vieja, {h} ruedas: {fmt(v, r)}")
    print("\n== 2 TARDE (buenas noticias decide; malas informa). Diferencia = tarde menos fresca [97,5%]")
    res2 = {}
    for d, dn in ((1, "buenas"), (-1, "malas")):
        for var, u, vn in (("A", 1.0, "A antes de la noticia"), ("B", 1.5, "B ya corrió")):
            for n, xs in MK:
                ys = [x for x in xs if x["dir"] == d]; t = [x for x in ys if x[var] >= u]
                o = []
                for h, k in ((5, "r5"), (20, "r20")):
                    v = dif(ys, k, var, u); r = rango(ys, lambda z: dif(z, k, var, u), 97.5) if v is not None else None
                    res2[d, var, n, h] = (v, r); o.append(f"{h} ruedas tarde {media(t, k) if t else float('nan'):+.2f}, dif {fmt(v, r)}")
                print(f"{dn} {vn} {n}: tarde {len(t)} de {len(ys)} | " + " | ".join(o))
    print("\n== VARA")
    try:
        v, r = res1["TODO", 20]; ok = r[0] > 0 and all(((res1.get((m, 20)) or (None,))[0] or -1) > 0 for m in ("CEDEARs", "Argentinas"))
        print("1 REPETIDAS:", "PASA" if ok else "NO PASA")
        for var in "AB":
            v, r = res2[1, var, "TODO", 20]; ms = [res2[1, var, m, 20][0] for m in ("CEDEARs", "Argentinas")]
            print(f"2 TARDE {var}:", "PASA" if v is not None and r[1] < 0 and all(x is not None and x < 0 for x in ms) else "NO PASA")
    except Exception as ex: print("no se pudo decidir:", repr(ex))


def main():
    t0 = time.time(); P = {}
    with ThreadPoolExecutor(4) as ex: crudos = dict(zip(ARG, ex.map(precio, [k + ".BA" for k in ARG])))
    ix = indice_grupo([p for p in crudos.values() if p[0]])
    print(f"índice del grupo: {len(ix[0])} ruedas, {ix[0][0] if ix[0] else '-'} a {ix[0][-1] if ix[0] else '-'}")
    for tk, p in crudos.items():
        a = alinear(p, ix) if p[0] else None
        if a: P["A", tk] = a
    print(f"precios: {len(P)} de {len(ARG)} papeles; faltan {[k for k in ARG if k not in {t for _, t in P}]}")
    if len(P) < 12: raise SystemExit("Yahoo no dio precios suficientes: la prueba no vale")
    R = random.Random(29); tareas = []
    for (m, tk), p in sorted(P.items()):
        dias = [f for f in p[0][71:-22] if f >= DESDE.isoformat()]
        tareas += [(m, tk, x) for x in R.sample(dias, min(POR_PAPEL, len(dias)))]
    R.shuffle(tareas)
    def uno(z):
        if time.time() - t0 > TOPE_SEG: return "corte"
        m, tk, dia = z; nombre = (ARG if m == "A" else EN)[tk]
        time.sleep(1.1); ts = titulares(tk, nombre, dia, m == "C")
        if ts is None: return "falla"
        if not ts: return "vacio"
        a = analizar(ts, nombre)
        if not a: return "sin signo"
        r = medir(P[m, tk], None, dia, a)
        return {"m": m, "tk": tk, "dia": dia, **a, **r} if r else "sin precio"
    with ThreadPoolExecutor(2) as ex: out = list(ex.map(uno, tareas))
    S = [x for x in out if isinstance(x, dict)]
    print(f"días sorteados {len(tareas)}: " + ", ".join(f"{k} {n}" for k, n in collections.Counter(x if isinstance(x, str) else "con señal" for x in out).items()))
    print("respuestas de Google:", dict(estado), f"| {time.time() - t0:.0f} s | por año:", dict(sorted(collections.Counter(x["dia"][:4] for x in S).items())))
    import csv
    previas = [{k: (v if k in ("m", "tk", "dia") else float(v)) for k, v in x.items()} for x in csv.DictReader(open("scripts/resultados/noticias_repetidas_tarde_datos_1_cedears.csv"))]
    print(f"CEDEARs de la primera corrida: {len(previas)}"); informe(S + previas)
    print("\n== MUESTRA de titulares juntados como un mismo hecho (para revisar a ojo)")
    g = [(x["tk"], x["dia"], h) for x in S for h in x["grupos"] if len(h) > 1]
    for tk, dia, h in random.Random(3).sample(g, min(25, len(g))): print(f"- {tk} {dia}: " + " // ".join(z[1][:90] for z in h[:4]))
    print("== MUESTRA de hechos contados por separado")
    g = [x for x in S if x["hechos"] > 1]
    for x in random.Random(4).sample(g, min(12, len(g))): print(f"- {x['tk']} {x['dia']}: " + " // ".join(h[0][1][:90] for h in x["grupos"][:4]))
    with open("scripts/resultados/noticias_repetidas_tarde_datos.csv", "w") as fh:
        ks = ["m", "tk", "dia", "dir", "tit", "hechos", "neto", "nuevo", "f_vieja", "f_nueva", "A", "B", "r5", "r20"]
        fh.write(",".join(ks) + "\n")
        for x in S: fh.write(",".join(f"{x[k]:.3f}" if isinstance(x[k], float) else str(x[k]) for k in ks) + "\n")


if __name__ == "__main__": main()
