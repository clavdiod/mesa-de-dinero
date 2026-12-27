"""27/12/2026 (pedido de Clau): vuelve a correr CRT y divergencia del RSI, con sus reglas originales, para anotar el resultado que faltaba.
SOLO PRUEBA, sin IOL, sin IA y sin la base de la mesa. Lo único distinto: la lista de papeles sale de data912 (pública) y no de la base; los 95 CEDEARs
"usados" son los que más plata operan hoy (en la prueba original eran los que seguía la mesa). NO mezclar en main."""
import os, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from mesa.datos.gratis import _S
from mesa.nucleo import almacen

ced, acc = PP.universo("cedears"), PP.universo("acciones")
monto = {str(x["symbol"]).upper(): float(x.get("v") or 0) * float(x.get("c") or 0) for x in _S.get("https://data912.com/live/arg_cedears", timeout=30).json()}
top = sorted(ced, key=lambda t: -monto.get(t, 0))
tit = {**{t: [0, 0, 0, 0, "cedears"] for t in top}, **{t: [0, 0, 0, 0, "acciones"] for t in acc}}
base = {"ui/panel": {"titulos": tit}, "cache/indice": {t: 1 for t in top[:95]}}
almacen.almacen_por_defecto = lambda *a, **k: base
print("papeles", len(ced), len(acc), flush=True)
for m in ("probar_crt", "probar_divergencia", "probar_divergencia2", "probar_divergencia3"):
    print("=====", m, flush=True)
    try: __import__(m).main()
    except Exception: traceback.print_exc(file=sys.stdout)
