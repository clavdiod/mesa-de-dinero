"""2/1/2027. CONTROL de probar_mejores_papeles.py, escrito después de ver que en CEDEARs los 10 que más habían ganado en 6 años le ganaron al grupo (+14 por año) y ANTES de ver este control. SOLO PRUEBA. NO mezclar en main.
LA DUDA: la lista de CEDEARs de hoy incluye a empresas que entraron porque ya habían ganado. ¿La ventaja es real o sale de esa lista?
1) S&P 500 COMO ERA: en cada enero se elige solo entre las empresas que ESE día estaban en el índice (fja05680/sp500). Misma máquina y mismas formas.
   La ventaja es REAL si los 10 que más ganaron le ganan al grupo con el rango 95% sobre cero a 1 año y también ganan a 2 años. Si no, era la lista.
   Límite: Yahoo no tiene a muchas que salieron; se informa cuántas faltan. Las que faltan por quiebra hacen ver mejor tanto al grupo como a los ganadores.
2) SIN LOS FENÓMENOS: los mismos CEDEARs sin los 5 papeles que más subieron de 2007 a 2026, y CEDEARs que además estaban en el S&P en cada fecha.
3) FRENCH, con las que quebraron adentro: el 10% que más subió entre 5 años y 1 año antes, contra el mercado, 2007-2026 y 1931-2006, sin costos."""
import io, os, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_mejores_papeles as MP
from probar_peores_anios import np, pd, r2, dice


def main():
    from mesa.datos import gratis as G
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.posiciones import APALANCADOS
    from mesa.agentes.fundamentos import NO_EMPRESA
    def todos(xs):
        baja = lambda t: {x["fecha"]: x["c"] for x in G.yahoo_ohlcv(t.replace(".", "-"), "max") if x["c"] > 0 and "2000" <= x["fecha"] < "2027"}
        with ThreadPoolExecutor(6) as e: return {t: pd.Series(v) for t, v in zip(xs, e.map(baja, xs)) if len(v) > 400}
    h = pd.read_csv(io.StringIO(G._S.get("https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Historical%20Components.csv", timeout=60).text)).sort_values("date"); mi = {y: set(h[h.date <= f"{y}-01-03"].tickers.iloc[-1].split(",")) for y in range(2007, 2027)}
    S = todos(sorted(set.union(*mi.values()))); dice("S&P COMO ERA", "con precio de ese año / miembros", {str(y): f"{sum(t in S and S[t].index[0] < str(y) and S[t].index[-1] >= str(y) for t in m)}/{len(m)}" for y, m in mi.items()})
    a = MP.correr("SP500 COMO ERA", S, mi)
    ys = {str(x["symbol"]).upper() for x in G._S.get("https://data912.com/live/arg_cedears", timeout=30).json()}; ys = sorted({t for t in ys if t.isalpha() and not (t[-1] in "DCB" and t[:-1] in ys)} - COBERTURAS - APALANCADOS - NO_EMPRESA); C = todos(ys)
    sube = pd.Series({t: v.iloc[-1] / v[v.index >= "2007"].iloc[0] for t, v in C.items() if v.index[0] < "2007-02" and v.index[-1] >= "2026-12"}).sort_values(ascending=False); dice("LOS QUE MAS SUBIERON 2007-2026", {k: r2(v, 0) for k, v in sube.head(8).items()})
    MP.correr("CEDEARS SIN LOS 5 FENOMENOS", {t: v for t, v in C.items() if t not in sube.index[:5]}); MP.correr("CEDEARS QUE ESTABAN EN EL S&P", C, mi)
    def fr(n):
        b = G._S.get(f"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{n}_CSV.zip", timeout=60, headers=G._UA).content; z = zipfile.ZipFile(io.BytesIO(b)); return z.read(z.namelist()[0]).decode("latin-1").splitlines()
    def tabla(ls, k):
        o, t = [], -1
        for i, l in enumerate(ls):
            p = [x.strip() for x in l.split(",")]
            if len(p[0]) == 6 and p[0].isdigit():
                if i == 0 or not ls[i - 1].split(",")[0].strip().isdigit(): t += 1
                if t == k: o.append([p[0]] + [float(x) for x in p[1:]])
            elif t > k: break
        return pd.DataFrame(o).set_index(0)
    try:
        f = tabla(fr("F-F_Research_Data_Factors"), 0); mk = f[1] + f[4]; L = fr("10_Portfolios_Prior_60_13")
        for k, et in ((0, "pesadas por tamaño"), (1, "partes iguales")):
            d = tabla(L, k).replace([-99.99, -999], np.nan)
            for a_, b_ in (("193101", "200612"), ("200701", "202612")):
                e = (d.index >= a_) & (d.index <= b_); g = d[e]; m = mk.reindex(g.index); an = lambda x: r2(((1 + x / 100).prod() ** (12 / len(x)) - 1) * 100); dice("FRENCH", et, f"{a_}-{g.index[-1]}", {"10% que mas subio": an(g[10]), "10% que menos": an(g[1]), "promedio de los 10 grupos": an(g.mean(axis=1)), "mercado": an(m)})
    except Exception as ex: dice("FRENCH", "ERROR", type(ex).__name__, str(ex)[:200])
    dice("REAL", a["ganaron 6 años"], a)


if __name__ == "__main__": main()
