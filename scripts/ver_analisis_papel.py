"""23/12: que dice la mesa de un papel que NO esta en cartera (solo lectura, no imprime capital ni tenencias)."""
import json, statistics as st, traceback
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos.cache import CacheHistorico
from mesa.agentes import ficha_frio, estructura, colas
TK = "AUSO"
N = lambda s: print("::notice::" + str(s)[:2600])
a = almacen_por_defecto(); cache = CacheHistorico(a)
e = a.get("ui/estado") or {}
p = a.get("ui/panel") or {}
x = (p.get("titulos") or {}).get(TK)
N(f"ronda {e.get('fecha')} {e.get('hora')} panel {p.get('fecha')} {p.get('hora')} {TK}={x}")
v = cache.velas(TK)
N(f"{len(v)} velas {v[0]['fecha']} a {v[-1]['fecha']}")
for k in range(0, 45, 15):
    N("VELAS " + "; ".join(f"{q['fecha'][5:]} {q.get('minimo')}/{q.get('maximo')}/{q['cierre']} v{q.get('volumen')}" for q in v[-45:][k:k + 15]))
c = [q["cierre"] for q in v]
pr = float(x[0]) if x and x[0] else c[-1]
N(f"precio {pr} | max 250r {max(c[-250:])} min 250r {min(c[-250:])} | m20 {st.mean(c[-20:]):.0f} m50 {st.mean(c[-50:]):.0f} m200 {st.mean(c[-200:]):.0f} | monto tipico 20r ${st.median([(q.get('volumen') or 0) * q['cierre'] for q in v[-20:]]):,.0f}")
atr = st.mean([q["maximo"] - q["minimo"] for q in v[-14:] if q.get("maximo") and q.get("minimo")])
for nom, ent in (("AHORA", pr), ("ZONA 2475", 2475.0)):
    d = min(0.12, max(0.05, 2 * atr / ent))
    plan = {"ticker": TK, "entrada": ent, "stop": round(ent * (1 - d), 1), "objetivo": round(ent * (1 + 2 * d), 1)}
    try:
        est = estructura.leer(v[-300:], ent, "acciones") or {}
        f = ficha_frio.ficha(v[-400:], ent, plan, est, [], "acciones", None, [], None)
        N(f"{nom} plan {plan} | {json.dumps({k: f.get(k) for k in ('veredicto', 'alertas', 'entrada_cara', 'rango_1m')}, ensure_ascii=False)}")
        N(f"{nom} FICHA " + ficha_frio.texto(f))
        N(f"{nom} ESTR " + estructura.frase(est))
    except Exception:
        N("ERR " + traceback.format_exc()[-500:].replace("\n", " | "))
d = (a.get("ui/debates") or {}).get(TK) or {}
s = d.get("supervisor") or {}
N(f"DEBATE {d.get('fecha')} {d.get('hora')} {s.get('veredicto')} | {s.get('titulo')} | {' / '.join(s.get('detalle') or [])}")
for l in ("favor", "contra"):
    N(l + " " + " || ".join(f"{q.get('agente')} ({q.get('fuerza')}): {q.get('texto')}" for q in d.get(l) or []))
N("COMITE " + json.dumps([q for q in ((e.get("comite") or {}).get("acta") or []) if q.get("ticker") == TK], ensure_ascii=False))
N("LISTA " + json.dumps([q for q in a.get("usuario/lista") or [] if isinstance(q, dict) and q.get("ticker") == TK], ensure_ascii=False))
