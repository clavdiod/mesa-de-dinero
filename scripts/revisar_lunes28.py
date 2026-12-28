"""28/12/2026: control posterior a claude/libreta-sin-sesgo y claude/ideas-solo-informan. SOLO LECTURA, sin IOL. Nada de la cartera (logs públicos)."""
import json
from collections import Counter

from mesa.agentes import comite
from mesa.agentes.oportunidades import SOLO_INFORMAN
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto
from mesa.nucleo.reloj import ahora


def no(*_, **__):
    raise RuntimeError("solo lectura")


def p(t, d):
    print("@@" + t + " " + json.dumps(d, ensure_ascii=False, default=str))


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
hoy = ahora().date()
lib, st = a.get("pronosticos/libreta") or [], a.get("ranking/stats") or {}
ab = [x for x in lib if x["estado"] in ("esperando", "en_curso")]
p("libreta", {"total": len(lib), "desde": min(x["fecha"] for x in lib), "hasta": max(x["fecha"] for x in lib), "nuevos_hoy": sum(x["fecha"] == hoy.isoformat() for x in lib),
              "estados": Counter(x["estado"] for x in lib), "abiertos_por_fecha": dict(sorted(Counter(x["fecha"] for x in ab).items())), "por_origen": Counter(x["origen"] for x in lib)})
w = comite.pesos_vivos(lib, st, hoy)
p("pesos", {k: {**(w.get(k) or {"peso": 1.0, "fuente": "sin datos: x1"}), "efectivo": min((w.get(k) or {}).get("peso", 1.0), comite.SOLO_CONFIRMA.get(k, 9))}
            for k in ("anticipador_mundo", "anticipador", "mundo", "anticipo")})
e = a.get("ui/estado") or {}
sen = [s for s in e.get("senales") or [] if str(s.get("agente", "")).startswith("oportunidades_")]
p("estado", {"claves_hora": {k: e.get(k) for k in ("fecha", "hora", "actualizado", "generado") if k in e}, "observadas": e.get("oportunidades_observadas"),
             "aprobadas_por_idea": Counter(o["setup"] for l in (e.get("oportunidades") or {}).values() for o in l),
             "senales_oportunidades": Counter(f"{(s.get('datos') or {}).get('setup')} dir={s.get('direccion')}" for s in sen)})
h = ((e.get("comite") or {}).get("historial") or {}).get(hoy.isoformat()) or []
p("acta_hoy", {"papeles": len(h), "aprobados": sum(bool(x.get("aprobada")) for x in h),
               "votos": {f"{q['agente']} x{q.get('peso')}": 1 for x in h for q in x.get("votos") or [] if q["agente"] in ("anticipador_mundo", "anticipador", "mundo", "anticipo") or q["agente"].startswith("oportunidades_")}})
s = [x for x in a.get("sim/posiciones") or [] if x["fecha"] == hoy.isoformat()]
p("papel_hoy", {f"{x} aprobada={y} informa={x in SOLO_INFORMAN}": n for (x, y), n in Counter((q["setup"], bool(q.get("aprobada"))) for q in s).items()})
