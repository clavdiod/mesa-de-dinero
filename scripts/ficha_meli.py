"""11/12/2026: MELI tras la compra del director Richard Sanders (Form 4: 3.500 acciones el 08/12 a ~US$1.436, US$5,03 M,
la más grande de un insider desde 2018). ¿Saltó? ¿Entrar o esperar? Ficha en frío en dólares, historia de caídas parecidas,
fundamentos de la SEC y lo que diga la mesa si la tiene en algún debate. No imprime nada de la cartera (logs públicos)."""
import json
import numpy as np
from mesa.datos import gratis
from mesa.agentes import ficha_frio, estructura, fundamentos
from mesa.nucleo.almacen import almacen_por_defecto
TK = "MELI"
a = almacen_por_defecto()
v = gratis.yahoo_ohlcv(TK, "10y")
viv = gratis.yahoo_vivo(TK, prepost=True)
vel = [{"fecha": x["fecha"], "cierre": x["c"], "maximo": x["h"], "minimo": x["l"], "apertura": x["o"], "volumen": x["v"]} for x in v]
c = np.array([x["c"] for x in v]); pr = viv.get("precio") or c[-1]
print(f"::notice::VIVO {json.dumps(viv, ensure_ascii=False, default=str)[:600]}")
y1 = c[-252:]
atr = np.mean([x["h"] - x["l"] for x in v[-14:]])
dist = min(0.15, max(0.06, 2.5 * atr / pr))
plan = {"entrada": pr, "stop": pr * (1 - dist), "objetivo": pr * 1.15}
est = estructura.leer(vel[-300:], pr, "cedears") or {}
fu = fundamentos.de(a, TK)
if not fu:
    try:
        fu = fundamentos.base_sec("0001099590")
        if fu and fu.get("eps_12m"):
            fu["pe"] = round(pr / fu["eps_12m"], 1)
            if fu.get("crec") and fu["crec"] > 0:
                fu["peg"] = round(fu["pe"] / (fu["crec"] * 100), 2)
            if fu.get("fcf_accion") is not None:
                fu["fcf_rinde"] = round(fu["fcf_accion"] / pr * 100, 2)
    except Exception as e:
        print(f"::notice::FUND error {e}")
f = ficha_frio.ficha(vel[-400:], pr, plan, est, [], "cedears", fundamentos=fu)
dd = pr / max(c[-20:]) - 1; r5 = pr / c[-6] - 1
dd1 = pr / y1.max() - 1
r20, r60 = [], []
for i in range(252, len(c) - 60):
    if abs(c[i] / c[i - 251:i + 1].max() - 1 - dd1) <= 0.06 and abs(c[i] / c[i - 19:i + 1].max() - 1 - dd) <= 0.05:
        r20.append(c[i + 20] / c[i] - 1); r60.append(c[i + 60] / c[i] - 1)
r20, r60 = np.array(r20), np.array(r60)
print(f"::notice::{TK} USD {pr:.2f} (cierre ant. {c[-1]:.2f}) · {dd*100:.1f}% desde máx 20r, {r5*100:+.1f}% en 5r · 1 año máx {y1.max():.2f} mín {y1.min():.2f} ({dd1*100:.1f}% desde el máx) · rango del año {(pr-y1.min())/(y1.max()-y1.min())*100:.0f}% · SMA50 {c[-50:].mean():.2f} SMA200 {c[-200:].mean():.2f} · stop usado {dist*100:.1f}%")
print("::notice::GRAFICO " + estructura.frase(est))
print("::notice::FICHA " + ficha_frio.texto(f).replace("\n", " ")[:3500])
if len(r20) >= 8:
    print(f"::notice::HISTORIA {TK} {len(r20)} ruedas parecidas: 20r mediana {np.median(r20)*100:+.1f}% suben {np.mean(r20>0)*100:.0f}% caen>10% {np.mean(r20<-.1)*100:.0f}% · 60r mediana {np.median(r60)*100:+.1f}% suben {np.mean(r60>0)*100:.0f}% peor10% {np.percentile(r60,10)*100:+.1f}%")
print(f"::notice::FUND {fu} | {fundamentos.frase(fu)}")
est_ui = a.get("ui/estado") or {}
d = (a.get("ui/debates") or {}).get(TK) or {}
if d:
    sup = d.get("supervisor") or {}
    print(f"::notice::DEBATE {d.get('fecha')} SUP {sup.get('veredicto')} | {sup.get('titulo')} | " + " / ".join(sup.get("detalle") or []))
    for lado in ("favor", "contra"):
        print(f"::notice::{lado.upper()} " + " || ".join(f"{s.get('agente')}: {s.get('texto')}" for s in (d.get(lado) or []))[:2000])
else:
    print("::notice::DEBATE la mesa no tiene debate de MELI")
mu = est_ui.get("mundo") or {}
print("::notice::NOTICIAS " + json.dumps([e for e in (mu.get("empresas") or []) if e.get("ticker") == TK], ensure_ascii=False)[:1500]
      + " PAPEL " + json.dumps(((a.get("mundo/papeles") or {}).get("papeles") or {}).get(TK), ensure_ascii=False)[:1500])
print("::notice::PROPUESTAS " + json.dumps([{k: p.get(k) for k in ("fecha", "decision", "estado", "veredicto", "motivo")} for p in (a.get("registro/propuestas") or []) if isinstance(p, dict) and str(p.get("ticker", "")).upper().startswith(TK)][-5:], ensure_ascii=False)[:1500])
try:
    for n in gratis.buscar_noticias("MercadoLibre", horas=96, max_items=8):
        print(f"::notice::NOTA {n.get('fecha','')} {n.get('titulo','')[:200]}")
except Exception as e:
    print(f"::notice::NOTA error {e}")
