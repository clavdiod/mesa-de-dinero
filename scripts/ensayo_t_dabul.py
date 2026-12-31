"""Ensayo con datos reales; no escribe en la mesa ni en la rama sombra-dabul."""
import json, subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=True)
from scripts import dabul_sombra as D
from mesa.agentes import t_dabul as T
D.main("/tmp/ensayo", True); x = json.load(open("/tmp/ensayo/puestos.json")); print("ENSAYO", x["fecha"], len(x["orden"]), x["orden"][:10])
class S:
    def get(self, *a, **k): return self
    def raise_for_status(self): pass
    def json(self): return x
for r in T.anotar_todas([{"ticker": t} for t in ("KO", "NVDA", "MELI")], lambda t: True, lambda: T.leer("2026-12-31", S())): print("ENSAYO", r)
