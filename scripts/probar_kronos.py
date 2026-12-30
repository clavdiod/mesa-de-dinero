"""30/12/2026 (pedido de Clau, por un tweet de @0xGky que promete "90% de aciertos"): Kronos, una IA que proyecta velas (github.com/shiyu-coder/Kronos).
SOLO PRUEBA, fuentes públicas (Yahoo, data912, Hugging Face): sin IOL, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. En dólares, con dividendos.
QUÉ VE: solo fechas posteriores a la publicación del modelo, para que no pueda haber visto lo que vino después: desde el 2/9/2025, o desde el último cambio
de los pesos en Hugging Face si es posterior.
PAPELES: los 200 CEDEARs con más plata operada en Nueva York en las 60 ruedas ANTERIORES al inicio.
FECHAS: una cada 10 ruedas. Kronos ve hasta el cierre de ese día y proyecta 20 ruedas. Se compra al cierre SIGUIENTE y se vende 10 o 20 ruedas después.
MODELO principal: Kronos-small con la configuración diaria de los autores (90 velas, T 0,6, top_p 0,9, 5 caminos). Informa: Kronos-mini con 400 velas.
NOTA: suba proyectada a 20 ruedas (o 10). Grupo = promedio de todos los papeles esa fecha, sin costo. Costo de la compra: 1,2% ida y vuelta.
VARA (small, 20 ruedas), las tres: (a) los 20 de mayor nota contra el grupo, neto, rango 99% sobre cero; (b) orden (RankIC) promedio, rango 95% sobre cero;
(c) (a) también sobre cero en la segunda mitad de las fechas. El rango sortea bloques de 2 fechas seguidas, porque las ventanas de 20 ruedas se pisan.
Informan: 10 ruedas, mini, los 20 peores, aciertos de sube o baja contra decir siempre "sube", y si la nota es solo la suba reciente dada vuelta.
Testigos: azar (tiene que dar cerca de -1,2) y tramposa (mira el futuro: tiene que pasar).
Límite: son unos 16 meses. Alcanza para descartar, no para confiar.
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import numpy as np
import pandas as pd

INICIO, N, PASO, PLAZOS, COSTO, TOP = "2025-09-02", 200, 10, (10, 20), 1.2, 20
MODELOS = {"small": ("NeoQuasar/Kronos-small", "NeoQuasar/Kronos-Tokenizer-base", 90, 512), "mini": ("NeoQuasar/Kronos-mini", "NeoQuasar/Kronos-Tokenizer-2k", 400, 2048)}
COL = ["open", "high", "low", "close", "volume"]
r2 = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 2)
r3 = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 3)
dice = lambda n, **k: print("@@", n, json.dumps(k, ensure_ascii=False), flush=True)


def velas(t):
    from mesa.datos import gratis
    for k in range(3):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(t.replace('.', '-'))}?period1=1640995200&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
            q = x["indicators"]["quote"][0]; d = pd.DataFrame({c: q[c] for c in COL}, index=pd.to_datetime(x["timestamp"], unit="s").strftime("%Y-%m-%d"), dtype=float)
            f = pd.Series(x["indicators"]["adjclose"][0]["adjclose"], d.index, dtype=float) / d.close
            for c in COL[:4]: d[c] *= f
            return d[~d.index.duplicated(keep="last")]
        except Exception: time.sleep(1 + k)
    return pd.DataFrame(columns=COL, dtype=float)


def pesos_desde():
    """Último cambio de los pesos en Hugging Face, de los modelos y los codificadores."""
    import requests
    u = ""
    for rep in sorted({r for m in MODELOS.values() for r in m[:2]}):
        fs = {}
        for arch in requests.get(f"https://huggingface.co/api/models/{rep}/tree/main?expand=true", timeout=30).json():
            if arch["path"].endswith((".safetensors", ".bin")): fs[arch["path"]] = arch["lastCommit"]["date"][:10]
        dice("PESOS", modelo=rep, ultimo_cambio=fs); u = max([u, *fs.values()])
    return u


def fechas(cal, ini):
    k = next(i for i, f in enumerate(cal) if f >= ini); return list(range(k, len(cal) - 1 - max(PLAZOS), PASO))


def preparar():
    import probar_permutacion as PP
    ini = max(INICIO, pesos_desde()); spy = velas("SPY"); cal = list(spy.dropna().index); ced = PP.universo("cedears")
    with ThreadPoolExecutor(6) as ex: V = dict(zip(ced, ex.map(velas, ced)))
    P = {c: pd.DataFrame({t: v[c] for t, v in V.items() if len(v) > 300}).reindex(cal) for c in COL}
    k = next(i for i, f in enumerate(cal) if f >= ini); ok = [t for t in P["close"] if all(P[c][t].iloc[k - 400:k].notna().mean() > .99 for c in COL)]
    plata = (P["close"] * P["volume"]).iloc[k - 60:k].mean()[ok]; el = sorted(plata.nlargest(N).index)
    A = np.stack([P[c][el].ffill(limit=3).to_numpy() for c in COL], -1); np.savez_compressed("datos.npz", A=A, cal=np.array(cal), tk=np.array(el), ini=np.array(ini))
    dice("DATOS", inicio=ini, cedears=len(ced), con_historia=len(ok), usados=len(el), fechas=len(fechas(cal, ini)), hasta=cal[-1])


def predecir(i, n):
    import torch
    from model import Kronos, KronosTokenizer, KronosPredictor
    torch.manual_seed(20261230 + i); torch.set_num_threads(os.cpu_count()); D = np.load("datos.npz"); A, cal, tk = D["A"], [str(x) for x in D["cal"]], D["tk"]; mias = fechas(cal, str(D["ini"]))[i::n]; T = pd.Series(pd.to_datetime(cal)); out = {}
    for m, (rep, tok, L, ctx) in MODELOS.items():
        tz, mo = KronosTokenizer.from_pretrained(tok).eval(), Kronos.from_pretrained(rep).eval(); pr = KronosPredictor(mo, tz, device="cpu", max_context=ctx)
        for f in mias:
            t0 = time.time(); X = A[f - L + 1:f + 1]; va = [j for j in range(len(tk)) if np.isfinite(X[:, j]).all()]; S = np.full((len(tk), max(PLAZOS)), np.nan)
            for a in range(0, len(va), 40):
                g = va[a:a + 40]; xs = [pd.DataFrame(X[:, j], columns=COL) for j in g]
                R = pr.predict_batch(xs, [T.iloc[f - L + 1:f + 1].reset_index(drop=True)] * len(g), [T.iloc[f + 1:f + 1 + max(PLAZOS)].reset_index(drop=True)] * len(g), pred_len=max(PLAZOS), T=.6, top_k=0, top_p=.9, sample_count=5, verbose=False)
                for j, z in zip(g, R): S[j] = z["close"].to_numpy() / X[-1, j, 3] - 1
            out[f"{m}_{f}"] = S; np.savez_compressed(f"pred_{i}.npz", **out); print(m, cal[f], len(va), "segundos", round(time.time() - t0), flush=True)


def rango(x, a):
    x = np.asarray(x); G = np.random.default_rng(20261230); n = len(x); k = G.integers(0, n, (10000, (n + 1) // 2)); m = x[np.stack([k, (k + 1) % n], -1).reshape(10000, -1)[:, :n]].mean(1); return [r3(v) for v in np.percentile(m, [(100 - a) / 2, 100 - (100 - a) / 2])]


def medir(carpeta="."):
    import glob
    D = np.load("datos.npz"); C, cal = D["A"][..., 3], [str(x) for x in D["cal"]]; Q = {k: v for p in glob.glob(f"{carpeta}/pred_*.npz") for k, v in np.load(p).items()}; F = fechas(cal, str(D["ini"])); G = np.random.default_rng(20261230)
    rk = lambda v: pd.Series(v).rank().to_numpy(); corr = lambda a, b: np.corrcoef(rk(a), rk(b))[0, 1]; vara = {}
    for m in MODELOS:
        fs = [f for f in F if f"{m}_{f}" in Q]; dice("CORRIDA", modelo=m, fechas_hechas=len(fs), fechas_previstas=len(F), desde=cal[fs[0]] if fs else None, hasta=cal[fs[-1]] if fs else None)
        if len(fs) < 10: continue
        for h in PLAZOS:
            Z = []
            for f in fs:
                s, y, b = Q[f"{m}_{f}"][:, h - 1], C[f + 1 + h] / C[f + 1] - 1, C[f] / C[f - 20] - 1; y0 = C[f + h] / C[f] - 1; k = np.isfinite(s + y + b + y0); s, y, b, y0 = s[k], y[k] * 100, b[k], y0[k]; o = np.argsort(-s); g = y.mean()
                Z.append((corr(s, y), y[o[:TOP]].mean() - g - COSTO, y[o[-TOP:]].mean() - g, ((s > 0) == (y0 > 0)).mean() * 100, (y0 > 0).mean() * 100, (s > 0).mean() * 100, corr(s, b), corr(-b, y), y[np.argsort(b)[:TOP]].mean() - g - COSTO, y[G.permutation(len(y))[:TOP]].mean() - g - COSTO, np.sort(y)[-TOP:].mean() - g - COSTO, g, y[o[:TOP]].mean() - COSTO, k.sum(), np.std(s) / np.std(y0)))
            Z = np.array(Z, float); ic, top, peor, ac, sube, dice_sube, cb, icb, topb, az, tr, gr, gana, n, disp = Z.T; mit = len(Z) // 2; a, b = rango(top, 99), rango(ic, 95)
            dice("RESULTADO", modelo=m, ruedas=h, fechas=len(Z), papeles=r2(n.mean()), orden_RankIC=r3(ic.mean()), orden_rango95=b, los20_contra_grupo_neto=r2(top.mean()), rango99=a, rango95=rango(top, 95), sin_costo=r2(top.mean() + COSTO), fechas_que_gana_pct=r2((top > 0).mean() * 100), primera_mitad=r2(top[:mit].mean()), segunda_mitad=r2(top[mit:].mean()),
                 gana_neto_por_compra=r2(gana.mean()), grupo_gana=r2(gr.mean()), los20_peores_contra_grupo_sin_costo=r2(peor.mean()), acierta_sube_o_baja_pct=r2(ac.mean()), decir_siempre_sube_pct=r2(sube.mean()), kronos_dice_sube_pct=r2(dice_sube.mean()), tamaño_del_pronostico_contra_real=r2(disp.mean()))
            dice("COMPARA", modelo=m, ruedas=h, nota_parecida_a_suba_reciente=r3(cb.mean()), orden_de_los_que_mas_cayeron=r3(icb.mean()), los20_que_mas_cayeron_neto=r2(topb.mean()), testigo_azar=r2(az.mean()), testigo_tramposa=r2(tr.mean()), tramposa_rango99=rango(tr, 99))
            vara[f"{m}_{h}"] = bool(a[0] > 0 and b[0] > 0 and top[mit:].mean() > 0)
            if m == "small" and h == 20: dice("POR_FECHA", neto={cal[f]: r2(x) for f, x in zip(fs, top)})
    dice("VARA", principal=vara.get("small_20"), todas=vara)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    {"preparar": preparar, "medir": lambda: medir("preds"), "predecir": lambda: predecir(int(sys.argv[2]), int(sys.argv[3]))}[sys.argv[1]]()
