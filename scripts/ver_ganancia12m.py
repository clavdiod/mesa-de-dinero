"""Diagnóstico: por qué faltan datos recientes, y la tabla completa armada en memoria (no guarda nada)."""
from datetime import date
from mesa.agentes import fundamentos as FU, ganancia12m as G
cik = FU._ciks()
for t in ("C", "NEE", "BKR", "XOM", "HAL"):
    f = FU._S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]}.json", headers=FU.H, timeout=60).json()["facts"]; g = f.get("us-gaap", {})
    print(f"::notice::{t} CIK {cik[t]} {list(f)} " + " || ".join(f"{k}: " + ", ".join(f"{x.get('start')}>{x['end']} pub {x.get('filed')}={x['val']}" for x in sorted(G._u(g, k, un), key=lambda x: x["filed"])[-3:])
          for k, un in [(k, "USD/shares") for k in G.EPS] + [(k, "USD") for k in G.GANANCIA] if G._u(g, k, un)))


class A(dict):
    def put(self, k, v): self[k] = v


r = FU.actualizar(A(), "SNDK NVDA COST TGT META AVGO GOOGL MSFT AAPL AMD MU NFLX BKNG F HAL VRSN FCX KO CVS UBER".split(), date.today())
for t, x in r.items(): print(f"::notice::{t}: ganancia {x.get('eps_12m')} al {x.get('al')} P/E {x.get('pe')} crece {x.get('crec')} PEG {x.get('peg')} split {x.get('split_al')}")
