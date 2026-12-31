"""Dibuja las etapas (marcadas mirando el pasado) y los avisos de suba de la Teoría Dabul, papel por papel."""
import json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as md
from matplotlib.patches import Patch; from matplotlib.lines import Line2D
import numpy as np
g = json.load(open("scripts/resultados/teoria_dabul_galeria.json")); F = "#fcfcfb"; CO = {"suba": "#2a78d6", "baja": "#e34948", "meseta": "#a9a8a2"}
fig, ax = plt.subplots(len(g), 1, figsize=(9, 2.35 * len(g) + 1.1), facecolor=F)
cubre = dias = ini = con = ep = bien = 0
for a, (t, v) in zip(ax, g.items()):
    x = np.array(v["fecha"], "datetime64[D]"); c = np.array(v["c"], float); ix = {f: i for i, f in enumerate(v["fecha"])}; a.set_facecolor(F); a.set_yscale("log"); a.plot(x, c, color="#0b0b0b", lw=1.3)
    for k, p, q in v["tramos"]:
        i, j = ix[p], ix[q]; a.axvspan(x[i], x[j], color=CO[k], alpha=.24, lw=0)
        if k != "meseta": a.text(x[(i + j) // 2], 1.02, f"{(c[j] / c[i] - 1) * 100:+.0f}%", transform=a.get_xaxis_transform(), ha="center", fontsize=8.5, color="#52514e")
    av = sorted(ix[f] for f in v["avisos"]["suba"]); a.plot(x[av], c[av], "^", ms=6, color="#eda100", mec=F, mew=.8, ls="")
    # cuenta honesta: subas con aviso en las 10 ruedas previas contra cualquier día con aviso en las 10 previas; y avisos (uno cada 20 ruedas) que cayeron en suba
    s = np.zeros(len(c), bool); s[av] = True; pre = np.array([s[max(0, i - 10): i + 1].any() for i in range(len(c))]); cubre += pre.sum(); dias += len(c)
    for k, p, _ in v["tramos"]:
        if k == "suba": ini += 1; con += pre[ix[p]]
    u = -99
    for i in av:
        if i - u >= 20 and i < len(c) - 60: u = i; ep += 1; bien += any(k == "suba" and ix[p] - 10 <= i <= ix[p] + 10 for k, p, _ in v["tramos"])
    a.set_title(t, loc="left", fontsize=12, fontweight="bold", color="#0b0b0b", pad=13); a.set_yticks([c.min(), c.max()]); a.set_yticklabels([f"US$ {c.min():.0f}", f"US$ {c.max():.0f}"], fontsize=8.5, color="#52514e"); a.minorticks_off(); a.tick_params(length=0, labelcolor="#52514e", labelsize=8.5); a.set_xlim(x[0], x[-1]); a.xaxis.set_major_locator(md.YearLocator()); a.xaxis.set_major_formatter(md.DateFormatter("%Y"))
    for z in a.spines.values(): z.set_visible(False)
print({"subas": ini, "con_aviso_10_ruedas_antes": int(con), "cualquier_dia_con_aviso_10_antes_pct": round(cubre / dias * 100, 1), "avisos_separados": ep, "avisos_junto_a_una_suba": bien})
fig.legend(handles=[Patch(color=CO["suba"], alpha=.35, label="Suba fuerte"), Patch(color=CO["baja"], alpha=.35, label="Baja fuerte"), Patch(color=CO["meseta"], alpha=.35, label="Meseta"), Line2D([], [], marker="^", ls="", color="#eda100", ms=8, label="Aviso de suba")], loc="upper center", ncol=4, frameon=False, fontsize=10, bbox_to_anchor=(.5, .975))
fig.suptitle("Teoría Dabul: las etapas de siete CEDEARs, 2023-2026", fontsize=14, fontweight="bold", y=.993); fig.text(.5, .004, "Precio en EE.UU., en dólares. Los colores se marcan mirando el pasado; los triángulos se sabían ese día.", ha="center", fontsize=9, color="#52514e")
fig.tight_layout(rect=(0, .012, 1, .96)); fig.savefig("scripts/resultados/teoria_dabul.png", dpi=130)
