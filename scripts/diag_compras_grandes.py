"""21/12 (Clau: "cómo se escaparon MOLI y SUPV"): repasa el seguimiento de compras grandes (papel/compras_grandes) y
rearma la ficha en frío de SUPV el 04/12 y de MOLI el 16/12 con la historia de ese día, para ver qué regla frenó o no.
Solo imprime datos de mercado (tickers, precios, motivos): los logs son públicos."""
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos.cache import CacheHistorico
from mesa.agentes import ficha_frio, estructura
import statistics as st

a = almacen_por_defecto()
cache = CacheHistorico(a)
lista = a.get("papel/compras_grandes") or []
print(f"::notice::compras grandes seguidas: {len(lista)}")
for x in lista:
    cie = x.get("cierres") or {}
    ult = cie[max(cie)] if cie else None
    dif = f"{(ult / x['precio_ref'] - 1) * 100:+.1f}%" if ult else "-"
    mx = max(cie.values()) if cie else None
    mxd = f"{(mx / x['precio_ref'] - 1) * 100:+.1f}%" if mx else "-"
    res = {k: (v.get("neto_pct"), v.get("acerto")) for k, v in (x.get("resultados") or {}).items()}
    print(f"::notice::{x.get('ticker')} {x.get('fecha')} {x.get('hora')} {'ENTRAR' if x.get('entrar') else 'no entrar'} "
          f"ref {x.get('precio_ref')} · ultimo {ult} ({dif}) · max cierre {mxd} · ruedas {len(cie)} · res {res} · motivos: "
          + " | ".join(x.get("motivos") or []))

for tk, dia, pr in (("SUPV", "2026-12-04", 1738.0), ("MOLI", "2026-12-16", 2380.0)):
    try:
        vel = [v for v in cache.velas(tk) if v.get("fecha", "") < dia]
        hoy_v = [v for v in cache.velas(tk) if v.get("fecha", "") >= dia]
        atr = st.mean([v["maximo"] - v["minimo"] for v in vel[-14:] if v.get("maximo") and v.get("minimo")])
        dist = min(0.12, max(0.05, 2 * atr / pr))
        plan = {"ticker": tk, "entrada": pr, "stop": round(pr * (1 - dist), 2), "objetivo": round(pr * (1 + 2 * dist), 2)}
        est = estructura.leer(vel[-300:], pr, "acciones") or {}
        f = ficha_frio.ficha(vel[-400:], pr, plan, est, [], "acciones", None, [], None) or {}
        cs = [v["cierre"] for v in vel if v.get("cierre")]
        caida = (cs[-1] / max(cs[-60:]) - 1) * 100
        print(f"::notice::{tk} {dia} a {pr}: plan stop {plan['stop']} obj {plan['objetivo']} (dist {dist * 100:.1f}%) · "
              f"caída 3 meses {caida:.1f}% · grafico {est.get('estado')} · veredicto {f.get('veredicto')} · caro {f.get('entrada_cara')} · "
              f"alertas {f.get('alertas')} · historia {f.get('historia')} · subida {f.get('subida')} · piso {f.get('piso')} · techo {f.get('techo')} · "
              f"max1a {f.get('max_1a')} hasta_max {f.get('hasta_max_pct')}% · lecturas {(f.get('lecturas') or {}).get('texto')}")
        print(f"::notice::{tk} después: " + ", ".join(f"{v['fecha'][5:]} {v.get('cierre')}" for v in hoy_v[:14]))
    except Exception as ex:
        import traceback
        print(f"::notice::{tk} ERR {ex} {traceback.format_exc()[-300:]}")
