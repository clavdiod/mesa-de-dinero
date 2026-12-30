"""29/12/2026: el Anticipador ARG entrenado como en la mesa (10 años, 20 ruedas, +12%), antes y después de sacar las divisiones mal cargadas.
SOLO PRUEBA, fuentes públicas, sin secretos ni IOL. No mezclar en main. Merval de Yahoo (corta el 16/10/2026): la mesa usa además BYMA Educa."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import probar_permutacion as PP
from mesa.agentes import anticipadores as A, volatil as V
from mesa.datos import gratis
uni = PP.universo("acciones"); limpia = A.sin_saltos; baj = {}
orig = gratis.yahoo_ohlcv
gratis.yahoo_ohlcv = lambda s, r="5y": baj.setdefault((s, r), None) or baj.__setitem__((s, r), orig(s, r)) or baj[(s, r)]  # los mismos precios para los dos
res = {}
for nom, fn in (("antes", lambda v, c="c": v), ("despues", limpia)):
    A.sin_saltos = fn; acc, mv, rp, ccl = A.datos_arg(uni, 10)
    ent = lambda **kw: A.entrenar_arg(acc, mv, rp, ccl, **{"horizonte": 20, "meta": 12.0, **kw})
    m = ent(); d, u = V.dias_arg(mv, rp); vo = V.capacitar(lambda **kw: ent(**kw), d, u, "Anticipador ARG")
    res[nom] = (m, vo, acc)
    print("@@", nom, json.dumps({"papeles": len(acc), "velas": sum(map(len, acc.values())), "activo": m["activo"], "umbral": m["umbral"], "prueba": m["prueba"], "volatil": {k: vo[k] for k in ("general", "especialista", "usar_especialista", "bueno", "peso")}}, ensure_ascii=False))
acc = res["despues"][2]; f = max(v[-1]["fecha"] for v in acc.values())
l = {}
for nom in ("antes", "despues"):
    m = res[nom][0]; l[nom] = [x["ticker"] for x in A.lista_arg(m, {k: v for k, v in acc.items() if v[-1]["fecha"] == f}, mv, rp, ccl, f) if x["prob"] >= m["umbral"]][:10]
print("@@ lista", f, {k: len(v) for k, v in l.items()}, "en comun", len(set(l["antes"]) & set(l["despues"])))
