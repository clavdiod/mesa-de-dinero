"""14/12/2026 SPCE: qué vio la mesa al proponerla a las 11:30 y qué dijo después (sin datos de la cartera)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
tk = "SPCE"
J = lambda x, n=3000: json.dumps(x, ensure_ascii=False, default=str)[:n]
props = [p for p in (a.get("registro/propuestas") or []) if p.get("ticker") == tk]
for p in props[-3:]:
    for i in range(0, 9000, 3000):
        s = J(p, 9000)[i:i + 3000]
        if s:
            print(f"::notice::PROP[{i}] {s}")
est = a.get("ui/estado") or {}
c = est.get("comite") or {}
print("::notice::ACTA " + J([x for x in (c.get("acta") or []) if x.get("ticker") == tk]))
deb = (a.get("ui/debates") or {}).get(tk) or {}
for i in range(0, 6000, 3000):
    print(f"::notice::DEBATE[{i}] " + J(deb, 6000)[i:i + 3000])
ops = [o for l in (est.get("oportunidades") or {}).values() for o in (l or []) if o.get("ticker") == tk]
print("::notice::OPS " + J(ops))
for k in ("posiciones/kostolany",):
    v = a.get(k) or {}
    print(f"::notice::{k} " + J({kk: vv for kk, vv in (v.items() if isinstance(v, dict) else []) if tk in J(vv, 100000)} or v, 3000))
al = [x for x in (a.get("ui/alertas") or []) if tk in J(x, 5000)]
for x in al[:6]:
    print("::notice::ALERTA " + J(x, 2500))
car = a.get("usuario/cartera") or {}
pos = [x for x in (car.get("posiciones") if isinstance(car, dict) else car) or [] if x.get("ticker") == tk]
print(f"::notice::CARTERA cargada={bool(pos)} cant20={[x.get('cantidad') == 20 for x in pos]} precio_ok={[abs((x.get('precio') or 0) - 4192.5) < 1 for x in pos]} campos={[sorted(x.keys()) for x in pos]}")
