"""El ranking argentino, EN SOMBRA (1/1/2027, aprobado por Clau): cada rueda anota los 5 mejores y los 5 peores entre las 30 acciones más operadas, y 20 ruedas después mide si acertó.

No propone, no vota, no frena y la mesa no lo lee. Solo fuentes públicas (Yahoo, data912, argentinadatos): sin IOL, sin IA, sin secretos, sin la base ni la cartera.
Por qué en sombra: el modelo dio +3,0 puntos en 2019-2026 y +0,2 en 2006-2018; la regla simple, +2,0 y +0,9 (scripts/resultados/ranking_largo.md en claude/prueba-ranking-largo). Ninguno paga la comisión de 1,2%.
  MODELO: árboles con 43 pistas; en cada año se usa el que aprendió hasta el 31/12 del año anterior.   REGLA: promedio de cuatro puestos (atrasado contra su sector y las líderes; cayó en 5 y 20 ruedas).
Guarda en la carpeta que se le pasa (la rama `sombra-ranking-arg`): una anotación por rueda, que nunca se pisa, informe.json e INFORME.md.  Uso: PYTHONPATH=. python scripts/ranking_arg_sombra.py CARPETA

CÓMO SE MIDE, fijado antes de la primera anotación: se entra al cierre de la rueda SIGUIENTE y se sale 20 ruedas después, sin comisión. DIFERENCIA = promedio de los 5 mejores menos el de los 5 peores.
  Las anotaciones de ruedas seguidas se pisan: cada 20 cuentan como UNA prueba. PRONTO hasta juntar 12 (un año). Después: CONFIRMA si el promedio es 3 veces su error o más; NO FUNCIONA si es cero o menos; si no, SIGUE.
  Con lo que se movió en 2019-2026 (unos 6 puntos por tramo), ver una diferencia de 3 puntos con esa vara lleva entre 2 y 3 años. Aunque confirme, para operar tiene que pagar la comisión.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from mesa.datos import gratis
from mesa.nucleo.reloj import ahora
from scripts import ranking_arg as RA

VERSION, PLAZO, CUANTOS, BLOQUES = "1", 20, 5, 12


def datos(hoy: str):
    """-> (D, pistas). Solo ruedas anteriores a hoy."""
    xs = {str(x["simbolo"]).upper() for x in gratis.data912("acciones")}
    xs = sorted({t for t in xs if t.isalnum() and not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"})
    baja = lambda t: [x for x in gratis.yahoo_ohlcv(t, "max") if x["c"] > 0 and x["fecha"] < hoy]
    with ThreadPoolExecutor(6) as ex:
        loc = {t: v for t, v in zip(xs, ex.map(lambda t: baja(t + ".BA"), xs)) if len(v) > 400}
        ny = {t: v for t, v in zip(RA.ADR, ex.map(lambda t: baja(RA.ADR[t]), RA.ADR)) if len(v) > 400}
    if "GGAL" not in loc or "GGAL" not in ny: raise RuntimeError("falta GGAL")
    cu = pd.Series([x["fecha"] for v in loc.values() for x in v if x["v"] > 0]).value_counts(); fe = sorted(cu[cu >= 8].index)
    D = RA.preparar(RA.panel(loc, fe), 30); N = RA.panel({t: v for t, v in ny.items() if t in loc}, fe)
    lr = lambda t: np.log(pd.Series({x["fecha"]: x["c"] for x in baja(t)}).sort_index()).diff().clip(-.3, .3)
    rp = pd.Series({x["fecha"]: float(x["valor"]) for x in gratis._json("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais") if x.get("valor") and x["fecha"] < hoy}).sort_index()
    rp = np.log(rp.reindex(sorted(set(rp.index) | set(fe))).ffill().reindex(fe)).diff().clip(-.3, .3)
    dolar = (D["r"]["GGAL"] - np.log(N["c"]["GGAL"] / N["c"]["GGAL"].shift())).clip(-.2, .2)
    return D, {**RA.pistas(D, N), **RA.nuevas(D, {"riesgo pais": rp, "petroleo": lr("CL=F"), "Brasil": lr("EWZ"), "S&P": lr("SPY"), "dolar": dolar})}


def puntaje_modelo(D, F, minimo=20000):
    """{ticker: puntaje} de la última rueda, con el modelo que aprendió hasta el 31/12 anterior (mismos parámetros que la prueba)."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    X = pd.DataFrame({k: (x if k.endswith("*") else x.rank(axis=1, pct=True)).stack(future_stack=True) for k, x in F.items()}).astype("float32")
    X = X[D["ok"].stack(future_stack=True).reindex(X.index)]; fe = D["c"].index; pos = {f: i for i, f in enumerate(fe)}; di = np.array([pos[f] for f in X.index.get_level_values(0)])
    Y = RA.simple(D, PLAZO)[0].rank(axis=1, pct=True).stack(future_stack=True).reindex(X.index).to_numpy(); ini = int(np.searchsorted(fe, fe[-1][:4]))  # primera rueda del año de la anotación
    tr = np.isfinite(Y) & (di < ini - PLAZO - 3); te = di == len(fe) - 1
    if tr.sum() < minimo: raise RuntimeError(f"pocos casos: {int(tr.sum())}")
    m = HistGradientBoostingRegressor(max_iter=200, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=5., random_state=1).fit(X[tr], Y[tr])
    return dict(zip(X.index.get_level_values(1)[te], m.predict(X[te]))), int(tr.sum())


def puntas(p: dict) -> dict:
    o = [t for t, v in sorted(p.items(), key=lambda q: (-q[1], q[0])) if v == v]
    return {"mejores": o[:CUANTOS], "peores": o[-CUANTOS:][::-1]}


def anotar(carpeta: Path, fecha: str, x: dict) -> bool:
    """Una por rueda. Si ya está, no se toca (así no se puede elegir después de ver el resultado)."""
    d = carpeta / "anotaciones"; d.mkdir(parents=True, exist_ok=True); p = d / f"{fecha}.json"
    if p.exists(): return False
    p.write_text(json.dumps({"fecha": fecha, "anotado": ahora().isoformat(timespec="minutes"), "version": VERSION, **x}, ensure_ascii=False), encoding="utf-8"); return True


def medir(c: dict, D) -> dict | None:
    """Ganancia simple desde el cierre siguiente, 20 ruedas, contra el grupo anotado ese día. None si todavía no terminó."""
    fe = list(D["c"].index)
    if c["fecha"] not in fe or fe.index(c["fecha"]) + 1 + PLAZO >= len(fe): return None
    i = fe.index(c["fecha"]); cie, e = D["c"], D["e"]; g = {}
    for t in c["grupo"]:
        if t not in cie: continue
        a, b = cie[t].iloc[i + 1], cie[t].iloc[i + 1 + PLAZO]; v = (b / a - 1) * 100
        if v == v and abs(v) < 150 and e[t].iloc[i + 2:i + 2 + PLAZO].notna().sum() >= PLAZO * .6: g[t] = v
    if len(g) < 15: return None
    m = lambda ts: [g[t] for t in ts if t in g]; todo = float(np.mean(list(g.values()))); out = {"fecha": c["fecha"]}
    for q in ("modelo", "regla"):
        a, b = m(c[q]["mejores"]), m(c[q]["peores"])
        if len(a) >= 3 and len(b) >= 3: out[q] = {"mejores": round(float(np.mean(a)) - todo, 2), "peores": round(float(np.mean(b)) - todo, 2), "diferencia": round(float(np.mean(a) - np.mean(b)), 2)}
    return out


def veredicto(dif: list[float]) -> dict:
    """Las anotaciones se pisan: cada 20 seguidas cuentan como una prueba."""
    b = [float(np.mean(dif[i:i + PLAZO])) for i in range(0, len(dif) - PLAZO + 1, PLAZO)]; n = len(b); r = {"anotaciones": len(dif), "pruebas": n, "promedio": round(float(np.mean(dif)), 2) if dif else None}
    if n < BLOQUES: return {**r, "estado": "PRONTO", "texto": f"Es pronto: {n} de {BLOQUES} pruebas"}
    me, er = float(np.mean(b)), float(np.std(b, ddof=1)) / n ** .5; est = "NO FUNCIONA" if me <= 0 else "CONFIRMA" if me >= 3 * er else "SIGUE"
    return {**r, "veces_el_error": round(me / er, 1) if er else None, "estado": est, "texto": {"NO FUNCIONA": "No funciona", "CONFIRMA": "Se confirma, pero falta ver si paga la comisión", "SIGUE": "A favor, sin alcanzar la vara"}[est]}


def informe(carpeta: Path, D) -> dict:
    co = [c for p in sorted((carpeta / "anotaciones").glob("*.json")) if (c := json.loads(p.read_text(encoding="utf-8")))["version"] == VERSION]; ms = [m for c in co if (m := medir(c, D))]
    v = {q: veredicto([m[q]["diferencia"] for m in ms if q in m]) for q in ("modelo", "regla")}; u = co[-1]; n = lambda x: f"{x:+.2f}".replace(".", ",")
    md = [f"# El ranking argentino, en sombra (rueda {u['fecha']})", "", "No son recomendaciones: con la historia no alcanzó para pagar la comisión.", ""]
    for q, t in (("modelo", "Modelo"), ("regla", "Regla simple")): md += [f"**{t}.** Mejores: {', '.join(u[q]['mejores'])}. Peores: {', '.join(u[q]['peores'])}. {v[q]['texto']}" + (f"; diferencia promedio {n(v[q]['promedio'])} puntos en {v[q]['anotaciones']} anotaciones." if v[q]["promedio"] is not None else "."), ""]
    md += ["| Rueda | Modelo: mejores | Peores | Diferencia | Regla: mejores | Peores | Diferencia |", "|---|---|---|---|---|---|---|"]
    md += [f"| {m['fecha']} | " + " | ".join(n(m[q][k]) if q in m else "-" for q in ("modelo", "regla") for k in ("mejores", "peores", "diferencia")) + " |" for m in ms[-30:]] + [""]
    x = {"actualizado": ahora().isoformat(timespec="minutes"), "version": VERSION, "ultima": {k: u[k] for k in ("fecha", "modelo", "regla")}, "anotaciones": len(co), "veredicto": v, "medidas": ms}
    (carpeta / "informe.json").write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8"); (carpeta / "INFORME.md").write_text("\n".join(md), encoding="utf-8"); return x


def main(carpeta):
    carpeta = Path(carpeta); hoy = ahora().date(); D, F = datos(hoy.isoformat()); fe = D["c"].index[-1]; grupo = [t for t in D["ok"].columns if D["ok"][t].iloc[-1]]
    if (hoy - date.fromisoformat(fe)).days > 6 or len(grupo) < 20: raise SystemExit(f"datos viejos o pocos papeles: {fe}, {len(grupo)}")
    mo, casos = puntaje_modelo(D, F); re_ = {t: float(x) for t, x in RA.simple_regla(F).iloc[-1].items() if t in grupo}
    nueva = anotar(carpeta, fe, {"modelo": puntas(mo), "regla": puntas(re_), "grupo": sorted(grupo), "casos": casos}); x = informe(carpeta, D)
    print("rueda", fe, "nueva", nueva, "casos", casos, json.dumps(x["ultima"], ensure_ascii=False), json.dumps(x["veredicto"], ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
