"""26/12: cierres de 10 años en dólares (acciones argentinas al CCL, CEDEARs con el precio de EE.UU.) para probar el rebalanceo.
No escribe en la base ni usa IOL. Lista fija elegida antes de ver resultados: lo más conocido y operado."""
from concurrent.futures import ThreadPoolExecutor
from mesa.agentes import anticipadores as AA
from mesa.datos import gratis
AR = "GGAL YPFD PAMP BMA TGSU2 CEPU TXAR ALUA EDN TRAN BBAR SUPV CRES COME TGNO4".split()
CE = "SPY QQQ DIA EEM AAPL MSFT GOOGL AMZN META NVDA AMD TSLA MELI KO PG JNJ WMT MCD XOM VALE PBR GLD BABA JPM BRK-B DIS T INTC PFE NKE".split()
acc = AA.datos_arg(AR, 10)[0]
with ThreadPoolExecutor(5) as ex:
    ced = dict(zip(CE, ex.map(lambda t: gratis.yahoo_ohlcv(t, "10y"), CE)))
for g, s in (("AR", acc), ("CE", ced)):
    for t, v in s.items():
        print(f"S|{t}|{g}|" + " ".join(f"{x['fecha'][2:].replace('-', '')}:{x['c']:.5g}" for x in v if x.get("c")))
