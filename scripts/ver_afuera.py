"""Muestra los fundamentos nuevos (empresas de afuera y XOM) con datos reales de la SEC. No guarda nada en la mesa, sin IOL."""
import json, time
from mesa.agentes import biblioteca as B, fundamentos as fu
cik, out = fu._ciks(), {}
for t in ("XOM NVDA KO JPM MELI BABA TSM VALE PBR NU ASML SAP SHEL BP AZN NVS TM HMC SONY JD BIDU NIO PDD SE GLOB ITUB BBD ABEV SPOT INFY RIO BHP UL "
          "HSBC NOK VIST").split():
    try:
        b = fu.base_sec(cik[t]) or {}
        out[t] = {"frase": fu.frase({**b, "sin_precio": 1}) if b else "SIN DATOS", "crudo": b.get("afuera") or {k: b.get(k) for k in ("eps_12m", "al", "pub", "crec", "fcf_accion", "trampa")}}
        if t in ("XOM", "KO"):
            s = B.datos_sec(cik[t]) or {}
            out[t]["libros"] = {k: (s.get(k) or [None])[-1] for k in ("eps", "ganancia", "ventas", "acciones", "patrimonio")}
    except Exception as ex:
        out[t] = {"falla": f"{type(ex).__name__}: {ex}"[:200]}
    time.sleep(.3)
json.dump(out, open("resultado_afuera.json", "w"), ensure_ascii=False, indent=1)
for t, x in out.items():
    print(f"::notice::{t}: {x.get('frase') or x.get('falla')}")
