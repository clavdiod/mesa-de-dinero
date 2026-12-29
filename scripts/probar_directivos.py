"""28/12/2026 (pedido de Clau): ¿las compras de directivos anticipan subas? Reglas DISTINTAS a la que ya se descartó el 23/10/2026
(cualquier compra de US$ 100.000 o más, 4 años, solo CEDEARs: +0,05% de mediana).
SOLO PRUEBA, fuentes públicas (formularios 4 de la SEC desde 2006, Yahoo): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
Compra: código P, formulario 4 original, directores o gerentes (no accionistas grandes a secas), US$ 25.000 o más por presentación.
Se cuenta desde que se PRESENTA (cuando se hace público) y se entra al cierre de la rueda siguiente. Un caso por papel y regla cada 60 ruedas.
Reglas:
  GRUPO: 3 o más personas distintas compraron en 30 días.
  JEFE:  el número 1 o el de finanzas (CEO o CFO) compró US$ 250.000 o más.
  CAIDA: compra de US$ 100.000 o más con el papel 20% o más abajo de su máximo de 252 ruedas.
  Informa: SIMPLE, cualquier compra de US$ 100.000 o más (la descartada, con más años).
Medida: rendimiento a 20 y 60 ruedas (120 informa) menos el promedio de los 15 papeles más parecidos del mismo día
(distancia al máximo de 252 ruedas y rendimiento de 20 ruedas; sin directivos comprando con esa regla en las 60 ruedas previas).
Vara, regla por regla y plazo por plazo: en CEDEARs Y en S&P 500 fuera de CEDEARs, (a) rango 99% por semestres sobre cero,
(b) exceso de 1,2 puntos o más (el costo de entrar y salir), (c) en el 30% final de los años el exceso sigue sobre cero, (d) 40 casos o más.
Testigo: los mismos papeles en fechas al azar (si también "ganan", el mérito es del papel y no del aviso).
Límite: solo empresas que hoy existen; las extranjeras no presentaban formulario 4, así que quedan afuera.
"""
import csv, io, json, os, re, sys, time, zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import panel, rango, r2

PLAZOS, ESPERA, N = (20, 60, 120), 60, 15
dice = lambda nom, **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
JEFE = re.compile(r"chief exec|\bceo\b|principal exec|chief financ|\bcfo\b|principal financ", re.I)


def sec(url, k=4):
    from mesa.agentes import fundamentos as FU
    from mesa.datos import gratis
    for i in range(k):
        r = gratis._S.get(url, headers=FU.H, timeout=120); time.sleep(.3)
        if r.status_code == 200: return r
        time.sleep(3 * (i + 1))
    raise SystemExit(f"SEC {r.status_code} en {url}")


def leer_zip(b, ciks):
    z = zipfile.ZipFile(io.BytesIO(b)); nom = {n.upper().split("/")[-1]: n for n in z.namelist()}
    t = lambda n, c: pd.read_csv(z.open(nom[n]), sep="\t", usecols=c, dtype=str, quoting=csv.QUOTE_NONE, on_bad_lines="skip", encoding="latin-1")
    s = t("SUBMISSION.TSV", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK"]); s["cik"] = pd.to_numeric(s.ISSUERCIK, errors="coerce")
    s = s[(s.DOCUMENT_TYPE == "4") & s.cik.isin(ciks)]
    x = t("NONDERIV_TRANS.TSV", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
    x = x[(x.TRANS_CODE == "P") & (x.TRANS_ACQUIRED_DISP_CD == "A") & x.ACCESSION_NUMBER.isin(s.ACCESSION_NUMBER)]
    v = (pd.to_numeric(x.TRANS_SHARES, errors="coerce") * pd.to_numeric(x.TRANS_PRICEPERSHARE, errors="coerce")).groupby(x.ACCESSION_NUMBER).sum()
    o = t("REPORTINGOWNER.TSV", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"]).fillna("")
    o = o[o.RPTOWNER_RELATIONSHIP.str.contains("director|officer", case=False)].drop_duplicates("ACCESSION_NUMBER")
    m = s.merge(v.rename("usd"), left_on="ACCESSION_NUMBER", right_index=True).merge(o, on="ACCESSION_NUMBER")
    m["fecha"] = pd.to_datetime(m.FILING_DATE, format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    m["jefe"] = m.RPTOWNER_TITLE.str.contains(JEFE)
    m = m[(m.usd >= 25_000) & (m.usd < 5e9)].dropna(subset=["fecha"])
    return m.rename(columns={"RPTOWNERCIK": "quien"})[["cik", "fecha", "quien", "usd", "jefe"]]


def bajar_compras(ciks):
    pag = sec("https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets").text
    links = sorted(set(re.findall(r'href="([^"]*?\d{4}q\d_form345\.zip)"', pag, re.I)), key=lambda u: u.split("/")[-1])
    out = [leer_zip(sec(u if u.startswith("http") else "https://www.sec.gov" + u).content, ciks) for u in links]
    d = pd.concat(out, ignore_index=True); dice("SEC", archivos=len(links), primero=links[0][-18:], ultimo=links[-1][-18:], compras=len(d), desde=d.fecha.min(), hasta=d.fecha.max())
    return d


def avisos(d, F, cal):
    """{regla: [(i, j)]}: i = última rueda conocida al presentar (se entra en i+1), j = papel."""
    C = F.to_numpy(float); col = {t: j for j, t in enumerate(F)}; cal = np.array(cal)
    mx = F.rolling(252, min_periods=200).max().to_numpy(); out = {k: [] for k in ("GRUPO", "JEFE", "CAIDA", "SIMPLE")}
    for tk, g in d[d.papel.isin(col)].sort_values("fecha").groupby("papel"):
        j = col[tk]; ult = {k: -10**9 for k in out}; dias = pd.to_datetime(g.fecha).to_numpy(); q, u, jf, fe = g.quien.to_numpy(), g.usd.to_numpy(), g.jefe.to_numpy(), g.fecha.to_numpy()
        for k in range(len(g)):
            i = np.searchsorted(cal, fe[k], side="right") - 1
            if i < 252 or i + 1 >= len(cal) or not np.isfinite(C[i, j]) or not np.isfinite(mx[i, j]): continue
            v = (dias <= dias[k]) & (dias > dias[k] - np.timedelta64(30, "D")) & (np.arange(len(g)) <= k)
            si = {"GRUPO": len(set(q[v])) >= 3, "JEFE": jf[k] and u[k] >= 250_000, "CAIDA": u[k] >= 100_000 and C[i, j] <= .8 * mx[i, j], "SIMPLE": u[k] >= 100_000}
            for r, ok in si.items():
                if ok and i - ult[r] >= ESPERA: out[r].append((i, j)); ult[r] = i
    return out


def excesos(ev, C, X1, X2, h, ocupados):
    """Exceso (en puntos) contra los N más parecidos del mismo día; nan si falta algo."""
    out = []
    for i, j in ev:
        if i + 1 + h >= len(C): out.append((np.nan, np.nan)); continue
        with np.errstate(all="ignore"): y = C[i + 1 + h] / C[i + 1] - 1
        dist = np.abs(X1[i] - X1[i, j]) / np.nanstd(X1[i]) + np.abs(X2[i] - X2[i, j]) / np.nanstd(X2[i])
        ok = np.isfinite(dist) & np.isfinite(y); ok[j] = False; ok &= ~ocupados[i]
        if not np.isfinite(y[j]) or ok.sum() < 3 * N: out.append((np.nan, np.nan)); continue
        c = np.flatnonzero(ok); c = c[np.argsort(dist[c])[:N]]; out.append(((y[j] - y[c].mean()) * 100, y[j] * 100))
    return np.array(out, float).reshape(-1, 2)


def medir(nom, F, cal, d):
    C = F.to_numpy(float); T, P = C.shape; R = np.random.default_rng(20261228)
    X1 = (F / F.rolling(252, min_periods=200).max()).to_numpy(); X2 = (F / F.shift(20)).to_numpy(); A = avisos(d, F, cal); pasa = {}
    dice(nom, papeles=P, con_compras=int(d.papel.isin(F.columns).groupby(d.papel).any().sum()), avisos={k: len(v) for k, v in A.items()})
    for r, ev in A.items():
        oc = np.zeros((T, P), bool)
        for i, j in ev: oc[i:i + ESPERA + 1, j] = True
        for h in PLAZOS:
            x = excesos(ev, C, X1, X2, h, oc); ok = np.isfinite(x[:, 0])
            if ok.sum() < 10: dice(nom, regla=r, ruedas=h, casos=int(ok.sum())); pasa[r, h] = False; continue
            e, y = x[ok].T; ii = np.array([i for i, _ in ev])[ok]; f = np.array(cal)[ii]; sem = np.array([int(s[:4]) * 2 + (int(s[5:7]) > 6) for s in f])
            o = np.argsort(f, kind="stable"); corte = f[o][int(len(f) * .7)]; fin = f >= corte; rg = rango(e, sem, R)
            az = []
            for _ in range(20):
                z = []
                for i, j in ev:
                    b = np.flatnonzero(np.isfinite(X1[:T - 1 - h, j]) & np.isfinite(C[1 + h:T, j]) & ~oc[:T - 1 - h, j])
                    if len(b): z.append((int(R.choice(b)), j))
                w = excesos(z, C, X1, X2, h, oc)[:, 0]; az.append(np.nanmean(w))
            p = bool(rg[0] > 0 and e.mean() >= 1.2 and e[fin].mean() > 0 and ok.sum() >= 40); pasa[r, h] = p
            dice(nom, regla=r, ruedas=h, casos=int(ok.sum()), exceso=r2(e.mean()), rango99=rg, mediana=r2(np.median(e)), le_gana_pct=r2((e > 0).mean() * 100),
                 sube_pct=r2((y > 0).mean() * 100), rinde=r2(y.mean()), peor10=r2(np.percentile(y, 10)), final_desde=corte, final_casos=int(fin.sum()), final_exceso=r2(e[fin].mean()), azar_mismos_papeles=r2(np.mean(az)), pasa=p)
    return pasa


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from probar_momentum_tendencia import bajar_adj
    cal = [f for f in bajar_adj("SPY").index if f >= "2004-06"]
    if len(cal) < 5000: raise SystemExit("Yahoo no dio SPY largo")
    tk2cik = {v["ticker"].upper().replace(".", "-"): int(v["cik_str"]) for v in sec("https://www.sec.gov/files/company_tickers.json").json().values()}
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    cik = {}
    for t in list(ced) + otras: cik.setdefault(tk2cik.get(t.upper().replace(".", "-")), t)  # una sola clase por empresa
    cik.pop(None, None); d = bajar_compras(set(cik)); d["papel"] = d.cik.astype(int).map(cik); res = {}
    for nom, tks in (("CEDEARS", ced), ("SP_FUERA", otras)):
        F = panel([t for t in tks if t in set(cik.values())], cal); res[nom] = medir(nom, F, cal, d[d.papel.isin(F.columns)])
    v = {f"{r} {h}": bool(res["CEDEARS"][r, h] and res["SP_FUERA"][r, h]) for r in ("GRUPO", "JEFE", "CAIDA") for h in (20, 60)}
    print("@@ VARA", json.dumps(v), "PASA" if any(v.values()) else "NO PASA", flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
