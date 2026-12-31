"""Ensayo (31/12/2026): la lista de provincias con datos públicos reales. No avisa, no usa secretos ni la base de la mesa."""
import json
from datetime import date
from mesa.agentes import noticias_pagador as N, provincias as P, renta_fija as R
from mesa.datos import bymaeduca as B, gratis
f = B.extraer(B.descargar())["flujos"]; f = {k: ({**f[v["base"]], "base": v["base"]} if "flujos" not in v and v.get("base") in f else v) for k, v in f.items()}
pan = {t["simbolo"]: [t["ultimo"], t["variacion"], t["compra"], t["venta"], g] for g in ("ons", "bonos") for t in gratis.data912(g)}
hoy = date(2026, 12, 30); r = R.proponer(pan, f, {k: v for k, v in f.items() if v.get("grupo") == "soberanos"}, hoy); r["ons"], r["pesos"] = r["ons"][:0], []
print("@@ ons aptas", len(r["ons_aptas"]), "ultimo rp", sorted(gratis.series_macro()["riesgo_pais"].items())[-1])
N.agregar(r); P.evaluar(r, hoy, hoy.isoformat(), gratis.series_macro()["riesgo_pais"])
for x in r["provincias"]: print("@@", json.dumps({k: x.get(k) for k in ("ticker", "base", "emisor", "precio", "spread_pct", "tir", "tir_byma", "duration", "vence", "premio", "lamina_minima", "noticias", "control")}, ensure_ascii=False))
print("@@ AVISO", json.dumps(P.aviso_compra(r, hoy, {}), ensure_ascii=False))
