import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import probar_semana_pasada as S, probar_permutacion as PP

FE = [str(d.date()) for d in pd.bdate_range("2020-01-06", periods=900)]

def panel(seed=1, N=30, T=900):
    R = np.random.default_rng(seed); C = 100 * np.exp(R.normal(0, .02, (T, N)).cumsum(0)); O = np.vstack([C[:1], C[:-1]]) * np.exp(R.normal(0, .003, (T, N)))
    return dict(O=O, H=np.maximum(O, C) * 1.004, L=np.minimum(O, C) * .996, C=C, V=np.full((T, N), 1e6))

def test_semana_previa_y_una_por_semana():
    P = panel(); mx, mn, s = S.semana_previa(P, FE)
    assert np.allclose(mx[7], P["H"][:5].max(0)) and np.allclose(mn[12], P["L"][5:10].min(0)) and np.isnan(mx[4]).all()
    X = S.primera(P["C"] > mx, s); assert max(X[s == k].sum(0).max() for k in np.unique(s)) == 1

def test_no_mira_el_futuro():
    P = panel(); Q = {k: v.copy() for k, v in P.items()}
    for k in "OHLC": Q[k][503:] *= 3
    a, b = S.semana_previa(P, FE), S.semana_previa(Q, FE)
    assert np.allclose(a[0][5:503], b[0][5:503]) and np.allclose(a[1][5:503], b[1][5:503])

def test_salida_y_testigos():
    PP.OPC.update(entrada="O", monto=0.0); P = panel(); mx, mn, s = S.semana_previa(P, FE)
    e, pe, x, px, ab = S.operar(P, mn, 300, 0, "corre")
    assert e == 301 and pe == P["O"][301, 0] and P["C"][x - 1, 0] < mn[x - 1, 0] and px == P["O"][x, 0] and ab
    r = S.medir("t", panel(N=120), FE)
    assert abs(r["azar"]["sin_comision_contra_grupo"][0]) < .6 and not r["SEM20"]["pasa"] and not r["SEMCORRE"]["pasa"] and r["tramposa"]["sin_comision_contra_grupo"][0] > 3
