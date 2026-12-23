"""Prueba (23/12/2026, rama aparte): baja series publicas y gratis (data912, BCRA, BYMA) para probar CER y ratios.
Sin IOL, sin claves, no escribe en la base. Imprime un gz en base64 para analizarlo afuera."""
import base64, gzip, json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from mesa.datos import byma, gratis, macro_ar
from mesa.datos.gratis import _S, _UA_JSON

URL = "https://data912.com/historical/{}/{}"
def hist(a):
    tipo, tk = a
    for _ in range(3):
        try:
            r = _S.get(URL.format(tipo, tk), headers=_UA_JSON, timeout=40)
            j = r.json()
            if isinstance(j, list):
                return tk, [[x.get("date"), x.get("c"), x.get("v")] for x in j if x.get("c")]
        except Exception as e:
            err = str(e)[:100]
    return tk, []

panel = gratis.data912("bonos")
vivos = {str(f.get("simbolo")): f.get("ultimo") for f in panel}
cer = sorted(t for t in vivos if t and not t.endswith(("D", "C")) and (t.startswith(("TZX", "TX", "DICP", "PARP", "CUAP", "DIP0", "PAP0")) or (t.startswith("X") and len(t) == 5)))
print("CER en panel:", cer)
fichas = {}
for t in cer:
    try: fichas[t] = byma.ficha(t)
    except Exception as e: fichas[t] = None
acc = "ALUA TXAR GGAL BMA BBAR YPFD PAMP TGSU2 TGNO4 CEPU".split()
bon = "GD30 AL30 GD35 AL35 GD38 AE38 GD41 AL41 AL30D GD30D AL30C".split()
ced = "QQQ SPY NVDA AMD GOOGL META".split()
ped = [("bonds", t) for t in cer + bon] + [("stocks", t) for t in acc] + [("cedears", t) for t in ced]
with ThreadPoolExecutor(4) as ex:
    series = dict(ex.map(hist, ped))
for t, s in series.items(): print(t, len(s), s[0][0] if s else None, s[-1][0] if s else None)
cerx = {}
for y in range(2021, 2028):
    cerx.update(macro_ar.bcra_serie(30, date(y, 1, 1), date(y, 12, 31)))
print("CER puntos", len(cerx))
z = base64.b64encode(gzip.compress(json.dumps({"series": series, "cer": cerx, "fichas": fichas, "vivos": {t: vivos[t] for t in cer}}, default=str).encode())).decode()
for i in range(0, len(z), 4000): print("DATA" + z[i:i+4000])
