"""05/12 (Clau: "si le sirve a los analistas está bien"): prueba histórica de las reglas de salida de la mesa
(alarma al toque o con análisis, objetivo, dejar correr, plazo de 3 meses, estirar si sigue en suba) con 10 años de
acciones argentinas (en dólares) y CEDEARs. Guarda el resultado en historia/reglas_salida para que lo lean los analistas.
Solo imprime cantidades y promedios (el log es público: nada de la cartera)."""
from concurrent.futures import ThreadPoolExecutor
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.config import config
from mesa.nucleo.reloj import ahora
from mesa.agentes import anticipadores as A, reglas_historia as R
from mesa.agentes.posiciones import APALANCADOS
from mesa.agentes.ficha_frio import COBERTURAS
from mesa.datos import gratis

a = almacen_por_defecto()
pan = (a.get("ui/panel") or {}).get("titulos") or {}
acc = A.datos_arg(sorted(tk for tk, x in pan.items() if x and len(x) > 4 and x[4] == "acciones"), 10)[0]
uni = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))
       and t not in APALANCADOS | COBERTURAS][:250]
with ThreadPoolExecutor(8) as ex:
    ced = {t: v for t, v in zip(uni, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), uni)) if len(v) > 300}
com = float(config()["capital"]["comision_ida_vuelta_pct"])
res = R.armar(acc, ced, ahora().date(), com)
res["fuente"] = f"10 años: {len(acc)} acciones argentinas (en dólares CCL) y {len(ced)} CEDEARs"
a.put(R.CLAVE, res)
print(f"::notice::{res['fuente']} · guardado en {R.CLAVE}")
for m in ("acciones", "cedears"):
    for tipo, r in (res.get(m) or {}).items():
        for cual in ("todas", "recientes"):
            t = r.get(cual) or {}
            if not (t.get("plan_fijo") or {}).get("casos"):
                continue
            filas = " | ".join(f"{k} {v['promedio']:+.1f}% (med {v['mediana']:+.1f}%, gana {v['ganadoras']}%, peor10 {v['peor10']:+.0f}%, {v['por_mes']:+.2f}%/mes)"
                               for k, v in t.items() if v.get("casos"))
            print(f"::notice::{m} {tipo} {cual} ({t['plan_fijo']['casos']} casos): {filas}")
        print(f"::notice::{m} {tipo} situaciones: {r['situaciones']}")
for c in res["conclusiones"]:
    print(f"::notice::{c}")
