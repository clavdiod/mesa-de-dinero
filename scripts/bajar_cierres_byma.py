"""26/12: baja cierres diarios de BYMA (gratis, ajustados) para probar la teoría del rebalanceo. No escribe ni usa IOL."""
import time
from datetime import date
from mesa.datos import byma
AR = "GGAL YPFD PAMP BMA TGSU2 CEPU TXAR ALUA EDN TRAN BBAR SUPV".split()
CE = "SPY QQQ AAPL MSFT GOOGL AMZN META NVDA AMD TSLA MELI KO PG JNJ WMT MCD XOM VALE PBR GOLD B GLD BABA JPM BRKB DIA EEM DISN T VIST".split()
for tk in AR + CE:
    v = byma.historial(tk, date(2018, 1, 1), date(2026, 12, 24))
    print(f"S|{tk}|{'AR' if tk in AR else 'CE'}|" + " ".join(f"{x['fecha'][2:].replace('-', '')}:{x['cierre']:g}:{x['volumen']:g}" for x in v))
    time.sleep(0.4)
