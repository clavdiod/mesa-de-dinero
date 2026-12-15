"""15/12: Analista de Colas en MODO SOMBRA. Se corre a mano: Actions -> configurar -> rama colas-sombra -> script colas_sombra.
SOLO LEE: el caché de históricos que ya tiene la mesa, tu cartera y Mi lista. No consulta IOL, no usa IA, no escribe nada.
El log es público: no imprime cantidades, precios de compra ni montos, solo estadísticas por papel.

1) Informe de hoy para tus papeles (cartera + Mi lista, sin marcar cuál tenés).
2) Prueba con la historia sobre todos los papeles del caché: ¿las probabilidades que da el modelo se cumplieron?
"""
import numpy as np

from mesa.agentes import colas
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cache = CacheHistorico(a)  # sin IOL: si un papel no tiene histórico guardado, se saltea

mios = sorted({str(x.get("ticker") or "").upper() for x in (a.get("usuario/cartera") or []) + (a.get("usuario/lista") or []) if x.get("ticker")})
print(f"::notice::Analista de Colas (sombra) · {len(mios)} papeles de cartera + Mi lista")
for tk in mios:
    f = colas.analizar(tk, cache.cierres(tk))
    if not f:
        print(f"::notice::{tk}: pocos datos en el caché para estimar colas")
        continue
    print(f"::notice::{tk} [{f['color']}] · vol hoy {f['vol_diaria_hoy']}%/día · cola de bajas {f['cola_bajas']} (xi {f['xi_bajas']}) · "
          f"peor día 1 en 100: -{f['peor_dia_1_en_100']}% (la normal diría -{f['peor_dia_segun_normal']}%) · "
          f"4 semanas: toca -8% {f['p_toca_menos8_20r']}% / toca +15% {f['p_toca_mas15_20r']}% · "
          f"ruido 10 ruedas -{f['ruido_10r']}% · tamaño máx {f['tamano_max_pct_capital']}% del capital · {f['lectura']}")

# ---- prueba con la historia: todos los papeles que el caché tiene con suficiente historia ----
casos, papeles = [], 0
for clave in a.listar("cache/lote/"):
    for tk, velas in (a.get(clave) or {}).items():
        cierres = [v["cierre"] for v in velas or [] if v.get("cierre")]
        if len(cierres) < colas.MIN_RETORNOS + colas.HORIZONTE + 30:
            continue
        cs = colas.probar_historia(cierres, paso=5, caminos=2000)
        if cs:
            casos += cs
            papeles += 1
res = colas.resumen_historia(casos)
if not res:
    print("::notice::Historia: no hay papeles con suficiente histórico en el caché")
else:
    print(f"::notice::Historia: {res['casos']} pronósticos fuera de muestra en {papeles} papeles")
    for c in res["calibracion_menos8"]:
        print(f"::notice::  tocar -8% en 4 semanas · el modelo decía {c['dice']} (prom {c['promedio_dicho']}%) -> pasó {c['paso_real']}% ({c['casos']} casos)")
    for c in res["calibracion_mas15"]:
        print(f"::notice::  tocar +15% en 4 semanas · el modelo decía {c['dice']} (prom {c['promedio_dicho']}%) -> pasó {c['paso_real']}% ({c['casos']} casos)")
    print(f"::notice::  días peores que el 'peor día 1 en 100': colas {res['dias_peores_que_var99_evt']}% · normal {res['dias_peores_que_var99_normal']}% (lo ideal es 1%)")
