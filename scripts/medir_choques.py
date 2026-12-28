"""27/12/2026 (Clau: "que ninguna enseñanza se oponga a otra y por chocar no opere"): dónde se frenan las compras. SOLO LECTURA, sin IOL.
Logs públicos: solo totales, sin tickers, sin precios y sin nada de la cartera."""
import json, re
from collections import Counter, defaultdict
from datetime import date, timedelta

from mesa.agentes import comite, posiciones, riesgo
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto
from mesa.nucleo.config import config, sector


def no(*_, **__):
    raise RuntimeError("solo lectura")


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
dice = lambda k, o: print("@@", k, json.dumps(o, ensure_ascii=False, default=str), flush=True)
tk_fuera = lambda t: re.sub(r"\$?\d[\d.,]*%?", "N", re.sub(r"\b[A-Z]{2,5}\d{0,2}[DC]?\b", "T", t))
hoy = date.today(); ps = a.get("registro/propuestas") or []; est = a.get("ui/estado") or {}; pan = (a.get("ui/panel") or {}).get("titulos") or {}
grupo = lambda t: (pan.get(t) or [None] * 5)[4]
semana = lambda f: (date.fromisoformat(f) - timedelta(days=date.fromisoformat(f).weekday())).isoformat()
# 1) propuestas por semana y línea, y cómo salieron
t = defaultdict(Counter)
for p in ps: t[semana(p["fecha"])][("posicion" if p.get("linea") == "posicion" else "comite") + " " + str(grupo(p["ticker"]))] += 1
dice("propuestas_por_semana", {k: dict(v) for k, v in sorted(t.items())})
for l in ("comite", "posicion"):
    xs = [p for p in ps if (p.get("linea") == "posicion") == (l == "posicion")]; r = [p["seguimiento"]["r_neto"] for p in xs if p["seguimiento"].get("r_neto") is not None]
    dice("resultado_" + l, {"n": len(xs), "estados": Counter(p["seguimiento"]["estado"] for p in xs), "decision": Counter(p.get("decision") for p in xs), "cerradas": len(r), "r_neto_prom": round(sum(r) / len(r), 2) if r else None, "ganan": sum(x > 0 for x in r), "ultima": max((p["fecha"] for p in xs), default=None)})
# 2) el tope por sector: qué cuenta como "abierta"
ab = [p for p in ps if p["seguimiento"]["estado"] in ("pendiente", "abierta")]
dice("abiertas_para_el_tope", {"por_sector": Counter(sector(p["ticker"]) for p in ab), "por_sector_y_decision": Counter(f"{sector(p['ticker'])} | {p.get('decision')} | {p['seguimiento']['estado']} | {'posicion' if p.get('linea') == 'posicion' else 'comite'}" for p in ab),
      "tope": config()["riesgo"]["max_por_sector"], "vencen": sorted({p["plan"]["vence"][:7] for p in ab})})
# reconstrucción: cuántas operaciones "otros" había abiertas cada día hábil
dias = {}
for k in range(45):
    d = (hoy - timedelta(days=k)); 
    if d.weekday() > 4: continue
    s = d.isoformat(); dias[s] = sum(1 for p in ps if sector(p["ticker"]) == "otros" and p["fecha"] < s and (p["seguimiento"].get("fecha_cierre") or "9") > s)
dice("abiertas_en_otros_por_dia", dict(sorted(dias.items())))
# 3) el Comité: acta de 15 días
co = est.get("comite") or {}; H = co.get("historial") or {}; mot, fr, frm, dd = Counter(), Counter(), Counter(), {}
for f, xs in H.items():
    dd[f] = {"votadas": len(xs), "aprobadas": sum(bool(x["aprobada"]) for x in xs), "propuestas": sum(bool(x.get("propuesta")) for x in xs), "cedears": sum(grupo(x["ticker"]) == "cedears" for x in xs)}
    for x in xs:
        if not x["aprobada"]: mot[tk_fuera(x["motivo"])[:90]] += 1
        else:
            fr[str(x.get("frio"))] += 1
            for m in re.split(r"; ", x.get("frio_motivo") or ""): frm[tk_fuera(m)[:110]] += 1
dice("comite_por_dia", dict(sorted(dd.items()))); dice("comite_rechazos", mot.most_common(12)); dice("aprobadas_y_despues_ficha", fr); dice("motivos_de_la_ficha", frm.most_common(25))
# 4) pesos y calibración de los analistas (dos sistemas distintos)
pv = co.get("pesos") or {}; cal = a.get("ranking/calibracion") or {}; pr = a.get("ranking/pesos") or {}
dice("analistas", {k: {"comite": (pv.get(k) or {}).get("peso"), "acierto": (pv.get(k) or {}).get("acierto"), "baja": (pv.get(k) or {}).get("baja"), "nivel": pr.get(k), "calibracion": (cal.get(k) or {}).get("factor"), "fuente": (cal.get(k) or {}).get("fuente")} for k in sorted(set(pv) | set(cal) | set(pr))})
# 5) debates de hoy/último día: qué dice Riesgo
D = a.get("ui/debates") or {}; rm, ver = Counter(), Counter(); g = Counter()
for tk, e in D.items():
    sup = e.get("supervisor") or {}; ver[f"{grupo(tk)} {sup.get('veredicto')}"] += 1; rr = e.get("riesgo") or {}
    if rr: g[f"{grupo(tk)} riesgo_ok={rr.get('ok')}"] += 1
    for m in rr.get("motivos") or []: rm[tk_fuera(m)[:80]] += 1
dice("ultimo_debate", {"fecha": Counter(e.get("fecha") for e in D.values()), "claves": sorted({k for e in list(D.values())[:5] for k in e}), "veredictos": ver, "riesgo": g, "motivos_riesgo": rm.most_common(10)})
# 6) auditor, revisión en frío semanal, candidatas de posiciones, señales de la última ronda
dice("auditor", Counter(f"{x.get('de')} | {x.get('regla')} | {x.get('accion')}" for x in a.get("auditor/hallazgos") or []).most_common(20))
fz = a.get("revision/frio") or {}; dice("control_frio", {"fecha": fz.get("fecha"), "alertas": fz.get("alertas"), "mercados": fz.get("mercados")})
c = a.get("posiciones/candidatas") or {}; k = a.get("posiciones/kostolany") or {}
dice("posiciones", {"candidatas": c.get("fecha"), "tipos": Counter(f"{x['tipo']} {grupo(x['ticker'])}" for x in c.get("lista") or []), "panico": k.get("fecha"), "n_panico": len(k.get("lista") or [])})
S = est.get("senales") or []; dice("senales_ultima_ronda", {"fecha": est.get("fecha"), "hora": est.get("hora"), "votos": Counter(f"{s['agente']} {s['direccion']:+d}" for s in S if s.get("direccion")).most_common(40)})
des = {}
for i in range(12):
    f = (hoy - timedelta(days=i)).isoformat(); x = a.get(f"jefe/descartes/{f}")
    if x: des[f] = len(x)
dice("descartes_por_dia", des)
# 7) cómo van las posiciones abiertas (en R), para no mirar solo las cerradas
va = [p["seguimiento"]["r_actual"] for p in ab if p["seguimiento"].get("r_actual") is not None]
dice("abiertas_van", {"n": len(va), "r_prom": round(sum(va) / len(va), 2) if va else None, "ganando": sum(x > 0 for x in va)})
