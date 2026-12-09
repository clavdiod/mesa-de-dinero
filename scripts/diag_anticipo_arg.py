"""09/12: ¿por qué el Anticipador ARG no marca nada? Solo cantidades y probabilidades (el log es público)."""
from mesa.agentes import anticipadores as _A, volatil as _V
from mesa.datos import gratis as _g3
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cache = CacheHistorico(a, None)
ma = a.get("anticipo_arg/modelo") or {}
pan = (a.get("ui/panel") or {}).get("titulos") or {}
acc = {}
for tk in cache.indice:
    if (pan.get(tk) or [None] * 5)[4] == "acciones":
        vs = cache.velas(tk)
        if len(vs) > 120:
            acc[tk] = [{"fecha": v["fecha"], "c": v["cierre"], "h": v.get("maximo") or v["cierre"], "l": v.get("minimo") or v["cierre"],
                        "v": v.get("volumen") or 0} for v in vs[-200:] if v.get("cierre")]
ult = sorted({v[-1]["fecha"] for v in acc.values() if v})
mv = {f: c for f, c in _g3.yahoo("^MERV", "6mo")}
mac = (a.get("macro/series") or {}).get("series") or {}
ccl_m = mac.get("ccl") or {}
rp = mac.get("riesgo_pais") or {}
print(f"::notice::acciones {len(acc)} (últimas fechas {ult[-3:]}), merval {len(mv)} (último {max(mv) if mv else None}), ccl {len(ccl_m)} (último {max(ccl_m) if ccl_m else None}), rp {len(rp)} (último {max(rp) if rp else None})")
acc2, mv2 = (_A.a_dolares(acc, ccl_m), _A.merval_dolares(mv, ccl_m)) if str(ma.get("version", "")).startswith("usd") else (acc, mv)
print(f"::notice::en dólares: acciones con datos {sum(1 for v in acc2.values() if v)}, merval {len(mv2)}")
vh, vpor = _V.hoy_volatil("arg", mv2, rp, (ma.get("volatil") or {}).get("umbral_vol"))
ma_d = _V.modelo_del_dia(ma, vh)
for f in ("2026-12-09", "2026-12-04", "2026-12-03"):
    la = _A.lista_arg(ma_d, acc2, mv2, rp, ccl_m, f)
    ps = sorted((x["prob"] for x in la), reverse=True)
    print(f"::notice::{f}: puntuados {len(la)}, umbral {ma_d.get('umbral')}, top probs {[round(p, 3) for p in ps[:5]]}")
