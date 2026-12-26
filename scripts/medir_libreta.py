"""26/12/2026: qué cambiaría HOY con claude/libreta-sin-sesgo. SOLO LECTURA (escritura bloqueada), sin IOL. Nada de la cartera."""
import json
from collections import Counter
from datetime import date

from mesa.agentes import comite
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto


def no(*_, **__):
    raise RuntimeError("solo lectura")


def viejo(lib, stats):
    out = {}
    for o in comite.ORIGENES:
        xs = [x for x in lib if x["origen"] == o and x["estado"] in ("se_dio", "fallo", "no_se_dio")]
        if len(xs) >= 10:
            hit = sum(x["estado"] == "se_dio" for x in xs) / len(xs)
            out[o] = {"peso": 0.0 if hit < 0.35 else comite._peso(hit)}
    return {**{k: v for k, v in comite.pesos_vivos([], stats).items()}, **out}


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no
lib, stats = a.get("pronosticos/libreta") or [], a.get("ranking/stats") or {}
v, n = viejo(lib, stats), comite.pesos_vivos(lib, stats, date(2026, 12, 28))
ef = lambda d, k: min((d.get(k) or {}).get("peso", 1.0), comite.SOLO_CONFIRMA.get(k, 9))
print("@@pesos " + json.dumps({k: {"antes": (v.get(k) or {}).get("peso", 1.0), "despues": (n.get(k) or {}).get("peso", 1.0), "efectivo_antes": ef(v, k), "efectivo_despues": ef(n, k),
                                 "fuente": (n.get(k) or {}).get("fuente")} for k in sorted(set(v) | set(n)) if (v.get(k) or {}).get("peso", 1.0) != (n.get(k) or {}).get("peso", 1.0)}, ensure_ascii=False))
hist = ((a.get("ui/estado") or {}).get("comite") or {}).get("historial") or {}
votos = Counter(q["agente"] for l in hist.values() for z in l for q in z.get("votos") or [] if ef(v, q["agente"]) != ef(n, q["agente"]))
kb = len(json.dumps(lib, ensure_ascii=False).encode()) / 1024
dias = len({x["fecha"] for x in lib if x["origen"] == "anticipo"}) or 1
print("@@resto " + json.dumps({"votos_de_los_que_cambian_en_el_acta": votos, "kb_hoy": round(kb), "pronosticos": len(lib), "por_dia": round(len(lib) / dias, 1), "kb_por_pronostico": round(kb / max(1, len(lib)), 2)}, ensure_ascii=False))
