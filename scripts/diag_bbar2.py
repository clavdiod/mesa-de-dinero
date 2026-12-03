"""BBAR 27/11: propuesta completa (sin señales repetidas), riesgo país de esos días e historial. Solo lectura."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
out = []
pr = next((x for x in (a.get("registro/propuestas") or []) if x.get("id") == "13ed073ae5"), {})
pr = {k: v for k, v in pr.items() if k not in ("senales", "resumen_jefe")}
out.append("PROP " + json.dumps(pr, ensure_ascii=False, default=str))
rp = ((a.get("macro/series") or {}).get("series") or {}).get("riesgo_pais") or {}
out.append("RP " + ",".join(f"{k}:{v}" for k, v in sorted(rp.items())[-25:]))
otras = [{k: x.get(k) for k in ("fecha", "hora", "ticker", "linea", "tipo_posicion", "decision")} for x in (a.get("registro/propuestas") or [])
         if "2026-11-24" <= (x.get("fecha") or "") <= "2026-11-28"]
out.append("OTRAS " + json.dumps(otras, ensure_ascii=False))
for tk in ("BBAR", "YPFD", "GGAL", "BMA", "SUPV"):
    c = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    out.append(f"HIST {tk} " + ",".join(f"{v.get('fecha', '')[5:]}:{v.get('cierre')}" for v in c[-30:]))
texto = " ##### ".join(out).replace("\n", " ")
for i in range(0, len(texto), 12000):
    print("::notice::" + texto[i:i + 12000])
