"""26/12/2026 (pedido de Clau): ¿es real el 95% de aciertos del Anticipador Mundo? SOLO LECTURA, sin IOL. Logs públicos: nada de la cartera.

Para cada pronóstico de la libreta de los tres anticipadores se rehace el resultado con las velas guardadas, contando TODOS los que ya
vencieron (cerrados o no), y se compara con lo que hizo cualquier papel del mismo grupo en las mismas ruedas (la "base").
  toco = el máximo llegó al objetivo dentro del plazo · fin = ganancia al cierre de la última rueda del plazo.
RESULTADO (26/12/2026, corrida 51976395103): el 95% está bien contado pero son 20 pronósticos de 2 días (15 y 16/12), en plena suba:
  rehecho 90% contra 58% de cualquier CEDEAR. Está en observación (examen: 30 contra 21 al azar, y rinde 0,21% contra 0,28%) y no votó nunca.
  Riesgo a futuro: pesos_vivos cuenta los de observación, y la libreta (600) guarda ~10 días: los de 20 ruedas no llegan a vencer.
Entrada: el precio de referencia que anotó la libreta; para la base, el cierre de la primera rueda.
"""
import json
from collections import Counter, defaultdict

import numpy as np

from mesa.agentes import comite
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto

COM = 1.2


def p(t, d):
    print(f"@@{t} " + json.dumps(d, ensure_ascii=False, default=float), flush=True)


def med(xs):
    return round(float(np.mean(xs)), 2) if len(xs) else None


def main():
    a = almacen_por_defecto()

    def no(*_, **__):
        raise RuntimeError("solo lectura")
    a.put = no
    if isinstance(a, AlmacenWorker):
        a.s.put = a.s.post = a.s.delete = no
    lib = a.get("pronosticos/libreta") or []
    hoy = max(x["fecha"] for x in lib)
    p("libreta", {"total": len(lib), "desde": min(x["fecha"] for x in lib), "hasta": hoy,
                  "por_origen": {o: {"desde": min(x["fecha"] for x in lib if x["origen"] == o), "n": n,
                                     **Counter(x["estado"] for x in lib if x["origen"] == o)} for o, n in Counter(x["origen"] for x in lib).items()}})
    p("pesos", comite.pesos_vivos(lib, a.get("ranking/stats") or {}))
    for k in ("anticipo/modelo", "anticipo_mundo/modelo", "anticipo_arg/modelo"):
        m = a.get(k) or {}
        p(k, {c: m.get(c) for c in ("activo", "horizonte", "meta", "umbral", "prueba", "motivo", "version", "fecha", "entrenado")})
        l = a.get(k.replace("modelo", "lista")) or {}
        p(k.replace("modelo", "lista"), {"fecha": l.get("fecha"), "horizonte": l.get("horizonte"), "meta": l.get("meta"), "n": len(l.get("lista") or []), "claves": list(l)[:12]})
    sen = Counter()
    for k in a.listar("senales/"):
        k = k if isinstance(k, str) else k.get("name", "")
        for s in (a.get(k) or {}).values():
            if s["agente"].startswith("anticipador"):
                sen[(s["agente"], k.split("/")[-1])] += 1
    p("senales", {f"{x[0]} {x[1]}": n for x, n in sorted(sen.items())})

    cache = CacheHistorico(a)
    grupos = {tk: x[4] for tk, x in ((a.get("ui/panel") or {}).get("titulos") or {}).items()}
    velas = {tk: [v for v in cache.velas(tk) if v.get("cierre")] for tk in cache.indice if grupos.get(tk) in ("acciones", "cedears")}
    for o in ("anticipador_mundo", "anticipador", "anticipador_arg"):
        xs = [x for x in lib if x["origen"] == o]
        if not xs:
            continue
        filas, sin = [], 0
        for x in xs:
            f0 = x.get("fecha_ref") or x["fecha"]
            vs = [v for v in velas.get(x["ticker"], []) if f0 <= v["fecha"] <= x["vence"]]
            if x["vence"] > hoy or not x.get("ref") or len(vs) < 2:
                sin += 1
                if x["vence"] <= hoy:
                    p("sin_datos", {"o": o, "tk": x["ticker"], "ref": bool(x.get("ref")), "velas": len(vs), "estado": x["estado"]})
                continue
            r = x["ref"]
            toco = max((v.get("maximo") or v["cierre"]) for v in vs[1:]) / r - 1
            base_t, base_f = [], []
            for tk, ws in velas.items():
                if grupos.get(tk) != grupos.get(x["ticker"]):
                    continue
                w = [v for v in ws if f0 <= v["fecha"] <= x["vence"]]
                if len(w) >= 2 and abs(w[-1]["cierre"] / w[0]["cierre"] - 1) < 0.8:
                    base_t.append(max((v.get("maximo") or v["cierre"]) for v in w[1:]) / w[0]["cierre"] - 1 >= x["objetivo_pct"] / 100)
                    base_f.append((w[-1]["cierre"] / w[0]["cierre"] - 1) * 100)
            filas.append({"f": x["fecha"], "tk": x["ticker"], "est": x["estado"], "toco": toco >= x["objetivo_pct"] / 100, "fin": (vs[-1]["cierre"] / r - 1) * 100,
                          "peor": (min((v.get("minimo") or v["cierre"]) for v in vs[1:]) / r - 1) * 100, "bt": np.mean(base_t) if base_t else np.nan, "bf": np.mean(base_f) if base_f else np.nan,
                          "obs": bool(x.get("observacion")), "obj": x["objetivo_pct"], "ruedas": len(vs)})
        cerr = [x for x in xs if x["estado"] in ("se_dio", "fallo", "no_se_dio")]
        r = {"n": len(xs), "estados": Counter(x["estado"] for x in xs), "observacion": sum(bool(x.get("observacion")) for x in xs),
             "abiertos_con_plazo_vencido": sum(x["estado"] in ("en_curso", "esperando") and x["vence"] < hoy for x in xs),
             "tickers_distintos": len({x["ticker"] for x in xs}), "fechas": Counter(x["fecha"] for x in xs),
             "objetivos": Counter(x["objetivo_pct"] for x in xs), "dias_hasta_cumplir": Counter(
                 (np.datetime64(x["fecha_cierre"]) - np.datetime64(x["fecha"])).astype(int).item() for x in xs if x["estado"] == "se_dio"),
             "cierre_libreta_pct": round(100 * sum(x["estado"] == "se_dio" for x in cerr) / len(cerr)) if cerr else None,
             "abiertos_van": med([x["ahora_pct"] for x in xs if x["estado"] == "en_curso"]), "no_vencidos_o_sin_dato": sin}
        if filas:
            r["vencidos"] = {"n": len(filas), "toco_pct": round(100 * np.mean([z["toco"] for z in filas])), "base_toco_pct": round(100 * np.nanmean([z["bt"] for z in filas])),
                             "fin": med([z["fin"] for z in filas]), "base_fin": round(float(np.nanmean([z["bf"] for z in filas])), 2), "fin_neto": round(med([z["fin"] for z in filas]) - COM, 2),
                             "suben_neto_pct": round(100 * np.mean([z["fin"] > COM for z in filas])), "peor_medio": med([z["peor"] for z in filas])}
            d = defaultdict(list)
            for z in filas:
                d[z["f"]].append(z)
            r["por_fecha"] = {f: [len(v), round(100 * np.mean([z["toco"] for z in v])), round(100 * np.nanmean([z["bt"] for z in v])), med([z["fin"] for z in v]), round(float(np.nanmean([z["bf"] for z in v])), 2)] for f, v in sorted(d.items())}
        p(o, r)
    ac = ((a.get("ui/estado") or {}).get("comite") or {}).get("historial") or {}
    con = sin_ = total = 0
    for f, l in ac.items():
        for z in l:
            v = [q for q in z.get("votos") or [] if q.get("agente") == "anticipador_mundo" and q.get("voto", 0) > 0]
            if z.get("aprobada"):
                total += 1
                if v:
                    con += 1
                    fa = z["favor"] - (v[0]["voto"] / 2 if v[0].get("cuenta", True) else 0)
                    sin_ += not (fa >= comite.MINIMO_FAVOR and fa >= comite.RELACION * z["contra"])
    p("comite", {"dias": len(ac), "aprobadas": total, "con_voto_de_mundo": con, "no_pasarian_con_voto_x1": sin_,
                 "votos_mundo": Counter((q.get("peso"), z.get("aprobada")).__str__() for l in ac.values() for z in l for q in z.get("votos") or [] if q.get("agente") == "anticipador_mundo")})


main()
