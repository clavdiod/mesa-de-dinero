"""Muestra el chequeo de trampa de hoy en empresas conocidas (solo SEC, no guarda nada)."""
import time
from mesa.agentes import fundamentos as fu, trampa as T
cik = fu._ciks()
for t in "NVDA AVGO AMD MU PLTR COST TGT WMT MSFT AAPL GOOGL META AMZN KO PFE XOM MRNA F".split():
    try:
        b = fu.base_sec(cik[t]) or {}
        print(f"::notice::{t}: al {(b.get('trampa') or {}).get('al')} medidas {(b.get('trampa') or {}).get('medidas')} · {T.frase(b.get('trampa')) or 'sin señales'}")
    except Exception as ex:
        print(f"::notice::{t}: falló {type(ex).__name__}")
    time.sleep(.3)
