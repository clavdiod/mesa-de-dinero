"""Muestra el crecimiento exigido de hoy en empresas conocidas (SEC y Yahoo; no guarda nada ni lee la cartera)."""
from datetime import date
from mesa.agentes import exigido as X, fundamentos as fu


class A(dict):
    def put(self, k, v): self[k] = v


r = fu.actualizar(A(), "AAPL MSFT GOOGL AMZN META NVDA AVGO AMD MU TSLA PLTR KO PEP MCD COST WMT DIS NFLX JNJ PFE XOM CVX V MA AXP PYPL UBER JPM BRK.B MELI COIN BABA ORCL CRM INTC CAT".split(), date.today())
for t, x in r.items():
    print(f"::notice::{t} US$ {x.get('precio_usd')} gan {x.get('eps_12m')} caja {x.get('caja_12m')} al {x.get('al')} {x.get('exigido')} | {X.frase(x.get('exigido'), x, motivos=True)}")
