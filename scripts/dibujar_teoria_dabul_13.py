"""Los 13 CEDEARs más, con toda su historia: etapas (marcadas mirando el pasado) y avisos de suba del modelo, solo en años que no estudió."""
import json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as md, numpy as np
from matplotlib.patches import Patch; from matplotlib.lines import Line2D
g = json.load(open("scripts/resultados/teoria_dabul_galeria_13.json")); F = "#fcfcfb"; CO = {"suba": "#2a78d6", "baja": "#e34948", "meseta": "#a9a8a2"}; G = "#52514e"
fig, ax = plt.subplots(len(g), 1, figsize=(11, 1.95 * len(g) + 1), facecolor=F)
for a, (t, v) in zip(ax, g.items()):
    x = np.array(v["fecha"], "datetime64[D]"); c = np.array(v["c"], float); ix = {f: i for i, f in enumerate(v["fecha"])}; a.set_facecolor(F); a.set_yscale("log")
    for k, p, q in v["tramos"]: a.axvspan(x[ix[p]], x[ix[q]], color=CO[k], alpha=.3 if k != "meseta" else .2, lw=0)
    a.plot(x, c, color="#0b0b0b", lw=1); e, z = np.datetime64("2002-10-01"), np.datetime64("2019-04-01")
    s = [d for d in np.array(v["avisos"]["suba"], "datetime64[D]")]; a.plot(s, [-.07] * len(s), "|", ms=7, color="#b87a00", mew=.8, transform=a.get_xaxis_transform(), clip_on=False)
    a.set_title(f"{t}  desde {v['fecha'][0][:4]}", loc="left", fontsize=11.5, fontweight="bold", color="#0b0b0b"); f = lambda n: f"US$ {n:,.0f}".replace(",", ".") if n >= 10 else f"US$ {n:.2f}".replace(".", ",")
    a.set_yticks([c.min(), c.max()]); a.set_yticklabels([f(c.min()), f(c.max())]); a.minorticks_off(); a.tick_params(length=0, labelcolor=G, labelsize=8.5); a.tick_params(axis="x", pad=15); a.set_xlim(x[0], x[-1]); a.xaxis.set_major_locator(md.AutoDateLocator(maxticks=9)); a.xaxis.set_major_formatter(md.DateFormatter("%Y"))
    for q in a.spines.values(): q.set_visible(False)
fig.suptitle("Teoría Dabul: 13 CEDEARs más, con toda su historia", fontsize=15, fontweight="bold", y=.996)
fig.legend(handles=[Patch(color=CO["suba"], alpha=.4, label="Suba fuerte"), Patch(color=CO["baja"], alpha=.4, label="Baja fuerte"), Patch(color=CO["meseta"], alpha=.35, label="Meseta"), Line2D([], [], marker="|", ls="", color="#b87a00", ms=10, mew=1.5, label="Aviso de suba (rayitas abajo)")], loc="upper center", ncol=4, frameon=False, fontsize=10.5, bbox_to_anchor=(.5, .988))
fig.text(.5, .003, "Precio en EE.UU., en dólares. Los colores se marcan mirando el pasado. Sin avisos de 10/2002 a 3/2019: son los años con los que aprendió.", ha="center", fontsize=9, color=G)
fig.tight_layout(rect=(0, .008, 1, .977)); fig.savefig("scripts/resultados/teoria_dabul_13.png", dpi=115)
