"""02/12: veredicto del analista 🎩 Buffett sobre Lemonade (LMND), pedido de Clau. Solo datos públicos de la SEC."""
from mesa.agentes import biblioteca as B
from mesa.agentes.fundamentos import _ciks
from mesa.datos import gratis
c = _ciks().get("LMND"); print("cik", c)
s = B.datos_sec(c)
for k in ("ganancia", "ventas", "bruto", "costo", "gastos_adm", "ebit", "intereses", "patrimonio", "acciones", "deuda_lp", "caja", "amortizacion", "capex", "act_corr", "pas_corr"):
    print(k, [(e, f, round(v / 1e6, 1)) for e, f, v in (s.get(k) or [])][-6:])
p = float(gratis.yahoo_vivo("LMND").get("precio") or 0); tb = B.tasa_bono_eeuu(); print("precio", p, "bono", tb)
q = B.evaluar_buffett(s, p, ticker="LMND", tasa_bono=tb); print(q)
print(B.frase_buffett(q)); print(B.resumen_buffett(q))
