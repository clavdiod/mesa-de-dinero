"""22/12 (Clau): lee, sin escribir nada, los historicos guardados de CGPA2 y el aviso de compra grande.
Los logs son publicos: solo datos de mercado de CGPA2. No imprime textos de avisos (traen cantidad y capital)."""
import re
from mesa.nucleo.almacen import almacen_por_defecto

TK = "CGPA2"
a = almacen_por_defecto()


def n(t):
    print("::notice::" + t[:3500])


vel = (a.get("cache/lote/C") or {}).get(TK) or a.get(f"cache/diario/{TK}") or []
n(f"HISTORICO {TK}: {len(vel)} ruedas, de {vel[0]['fecha'] if vel else '-'} a {vel[-1]['fecha'] if vel else '-'}")
if vel:
    n("VELAS fecha/ap/max/min/cierre/vol: " + "; ".join(
        f"{v['fecha'][2:]} {v.get('apertura')} {v.get('maximo')} {v.get('minimo')} {v.get('cierre')} {v.get('volumen')}" for v in vel[-55:]))
    ult = vel[-250:]
    cs = [v["cierre"] for v in ult if v.get("cierre")]
    vs = [v["volumen"] for v in vel[-21:-1] if v.get("volumen")]
    n(f"RESUMEN 250 ruedas: min cierre {min(cs)} max cierre {max(cs)} | vol prom 20 previas {sum(vs) / len(vs) if vs else None:.0f}")
for x in [x for x in (a.get("papel/compras_grandes") or []) if TK in str(x.get("ticker"))][-6:]:
    n(f"COMPRA GRANDE {x.get('fecha')} {x.get('hora')} {'ENTRAR' if x.get('entrar') else 'NO ENTRAR'} ref {x.get('precio_ref')} motivos: "
      + " | ".join(x.get("motivos") or []))
sac = lambda p, t: (re.search(p, t) or [None, None])[1]
for x in [x for x in (a.get("ui/alertas") or []) if TK in str(x.get("ticker"))][:2]:
    t = str(x.get("texto") or "")
    n(f"AVISO {x.get('fecha')} {x.get('hora')} {x.get('ticker')} | limite {sac(r'límite ([0-9.,]+)', t)} | alarma {sac(r'Alarma de venta ([0-9.,]+)', t)} | objetivo {sac(r'Objetivo ([0-9.,]+)', t)}")
