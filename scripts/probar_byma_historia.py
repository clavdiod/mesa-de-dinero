"""26/12: ¿la web pública de BYMA (open.bymadata, ya usada por la mesa) da velas diarias de CEDEARs? No escribe nada."""
import time
from datetime import datetime
from mesa.datos.byma import _B, _H
from mesa.datos.gratis import _S
t = lambda s: int(datetime.fromisoformat(s).timestamp())
for tk in ("NVDA", "ASML", "ARM", "KO"):
    for suf in (" 24HS", ""):
        try:
            r = _S.get(_B + "chart/historical-series/history", headers=_H, timeout=30, verify=False,
                       params={"symbol": tk + suf, "resolution": "D", "from": t("2026-11-10"), "to": t("2026-12-26")})
            print(tk + suf, r.status_code, r.text[:200])
            d = r.json()
            for i, x in enumerate(d.get("t") or []):
                print("V", tk + suf, datetime.utcfromtimestamp(x), *(d[k][i] for k in "ohlcv"))
        except Exception as ex:
            print(tk + suf, type(ex).__name__, str(ex)[:150])
        time.sleep(1)
