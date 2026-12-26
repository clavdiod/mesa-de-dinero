"""26/12/2026: ¿la beta de una cartera de CEDEARs anticipa cuánto cae (o sube) cuando se mueve el S&P 500?

Carteras al azar de 5 papeles, 10 años. Con lo que se sabía cada día se calcula la beta y se mira qué pasó en las 21 y 63
ruedas siguientes, solo cuando el S&P se movió 7% o más. Compara ventanas y la beta "achicada" hacia 1 (Blume).
Yahoo; no lee la cartera ni la base de la mesa. Límite: lista de empresas elegida hoy (sesgo de supervivencia)."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from mesa.datos import gratis
U = ("AAPL MSFT GOOGL AMZN META NVDA TSLA AMD INTC MU QCOM AVGO TXN ORCL CRM ADBE CSCO IBM NFLX DIS KO PEP MCD SBUX WMT COST TGT HD NKE PG JNJ PFE "
     "MRK LLY ABBV BMY UNH AMGN GILD XOM CVX SLB OXY JPM BAC C WFC GS MS AXP V MA PYPL BRK-B CAT DE BA GE HON MMM LMT RTX FDX UPS T VZ TMUS F GM "
     "FCX NEM GOLD VALE PBR ITUB BBD ABEV BABA JD BIDU TSM ASML SAP NVO AZN BP SHEL HMY MELI SHOP SQ SPOT UBER ETSY EBAY AMAT LRCX MRVL ADI").split()
with ThreadPoolExecutor(6) as ex:
    ser = {s: dict(map(tuple, x)) for s, x in zip(["SPY", *U], ex.map(lambda s: gratis.yahoo(s, "10y"), ["SPY", *U])) if x}
F = sorted(ser["SPY"]); M = np.array([ser["SPY"][f] for f in F])
P = np.array([[ser[s].get(f, np.nan) for f in F] for s in U if s in ser]).T
R, rm = P[1:] / P[:-1] - 1, M[1:] / M[:-1] - 1
print(f"::notice::{P.shape[1]} papeles · {F[0]} a {F[-1]}")
rng = np.random.default_rng(7)
for h in (21, 63):
    for signo, nom in ((-1, "S&P cae 7%+"), (1, "S&P sube 7%+")):
        res = {(v, k): [] for v in (63, 126, 252, 504) for k in (0, 1)}; dias = []; rel = []
        for i in range(504, len(F) - h, 5):
            sp = M[i + h] / M[i] - 1
            if sp * signo < .07: continue
            ok = np.where(~np.isnan(P[i - 504:i + h + 1]).any(0))[0]
            if len(ok) < 20: continue
            sel = np.array([rng.choice(ok, 5, replace=False) for _ in range(60)])
            real = (P[i + h] / P[i] - 1)[sel].mean(1); dias.append(i); rel.append(real / sp)
            for v in (63, 126, 252, 504):
                a, m = R[i - v:i][:, ok], rm[i - v:i]
                b = np.full(P.shape[1], np.nan); b[ok] = ((a - a.mean(0)) * (m - m.mean())[:, None]).mean(0) / m.var()
                bc = b[sel].mean(1)
                for k in (0, 1):
                    e = bc if not k else .67 * bc + .33
                    res[v, k].append(np.stack([e * sp, real, e]))
        ep = 1 + sum(b - a > h for a, b in zip(dias, dias[1:])) if dias else 0
        out = []
        for (v, k), x in res.items():
            if not x: continue
            e, r, b = np.concatenate(x, 1) * 100
            err, uno = np.abs(e - r), np.abs(np.repeat([M[i + h] / M[i] - 1 for i in dias], 60) * 100 - r)
            q = np.argsort(b); t = len(q) // 3
            out.append(f"{v}{'b' if k else ''}: esperado {e.mean():+.1f} real {r.mean():+.1f} error típico {np.median(err):.1f} (sin beta {np.median(uno):.1f}) 1 de cada 10 quedó por debajo de lo esperado en {np.percentile(r - e, 10):+.1f}"
                       f" · beta baja {b[q[:t]].mean() / 100:.2f}: {r[q[:t]].mean():+.1f} / alta {b[q[-t:]].mean() / 100:.2f}: {r[q[-t:]].mean():+.1f}")
        print(f"::notice::{h} ruedas, {nom} · {len(dias)} fechas en {ep} tramos | " + " | ".join(out))
