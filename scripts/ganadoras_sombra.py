"""Las ganadoras de 6 años, EN SOMBRA (2/1/2027, pedido de Clau): una vez por mes anota los 10 CEDEARs que más ganaron en los 6 años anteriores y los sigue un año contra todo el grupo.

No propone, no vota, no frena y la mesa no lo lee. Solo fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin secretos, sin la base ni la cartera.
Por qué en sombra: con la lista de CEDEARs de hoy ganaban 25,6% por año contra 11,2% del grupo, pero esa lista ya incluye a las que después ganaron. Con las empresas que estaban en el S&P en cada fecha fue 12,9% contra 8,8%
  (rango de la diferencia -3,2 a +11,9), y a 2 años perdieron (scripts/resultados/mejores_papeles.md en claude/prueba-peores-anios). Anotando la lista ANTES, esa trampa no existe.
Guarda en la carpeta que se le pasa (la rama `sombra-ganadoras`): una anotación por mes, que nunca se pisa, informe.json e INFORME.md.  Uso: PYTHONPATH=. python scripts/ganadoras_sombra.py CARPETA

CÓMO SE MIDE, fijado antes de la primera anotación: se entra al cierre de la rueda SIGUIENTE, en partes iguales y sin reacomodar, y se mira a 63, 126 y 252 ruedas (3, 6 y 12 meses), con 1,2% de comisión ida y vuelta.
  DIFERENCIA = las 10 menos todo el grupo anotado ese día. También la peor caída de cada uno. Un papel que deja de cotizar queda con su último precio y se cuenta aparte.
  El veredicto usa solo los 12 meses. Las anotaciones se pisan: cada 12 cuentan como UNA prueba (un año). PRONTO hasta juntar 10. Después: NO FUNCIONA si el promedio es cero o menos; CONFIRMA si es 2 veces su error o más; si no, SIGUE.
  OJO: la diferencia se mueve unos 17 puntos de un año a otro. Si la ventaja real fuera de 4 puntos, diez años no alcanzan para confirmarla; sirve sobre todo para ver pronto si anda claramente mal o si cae demasiado.
"""
import json
import sys
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from statistics import mean, stdev

from mesa.datos import gratis
from mesa.nucleo.reloj import ahora

VERSION, ANIOS, CUANTOS, PLAZOS, COSTO, BLOQUES = "1", 6, 10, (63, 126, 252), .012, 10


def universo() -> list[str]:
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.fundamentos import NO_EMPRESA
    from mesa.agentes.posiciones import APALANCADOS
    xs = {str(x["simbolo"]).upper() for x in gratis.data912("cedears")}
    return sorted({t for t in xs if t.isalpha() and not (t[-1] in "DCB" and t[:-1] in xs)} - set(COBERTURAS) - set(APALANCADOS) - set(NO_EMPRESA))


def serie(velas: list[dict], hoy: str) -> list[tuple[str, float]]:
    """Cierres encadenados, solo de ruedas anteriores a hoy. Un salto de más de 65% en un día es una división mal cargada: no cuenta como ganancia."""
    o, n, a = [], 1.0, None
    for x in velas:
        if x["fecha"] >= hoy or not x["c"] > 0: continue
        if a and 1 / 1.65 < x["c"] / a < 1.65: n *= x["c"] / a
        a = x["c"]; o.append((x["fecha"], n))
    return o


def elegir(S: dict, fecha: str) -> dict:
    """Con lo que se sabía hasta `fecha`. Entra quien cotiza desde hace 6 años o más y tiene precio de la última semana."""
    ini = f"{int(fecha[:4]) - ANIOS}{fecha[4:]}".replace("-02-29", "-02-28"); g = {}
    for t, s in S.items():
        fs = [f for f, _ in s]; b, a = bisect_right(fs, fecha) - 1, bisect_right(fs, ini) - 1
        if a < 0 or b < 0 or (date.fromisoformat(fecha) - date.fromisoformat(fs[b])).days > 7 or b - a < 252 * ANIOS * .9: continue
        g[t] = s[b][1] / s[a][1]
    o = sorted(g, key=lambda t: (-g[t], t))
    return {"elegidas": o[:CUANTOS], "ganaron_por_anio_pct": {t: round((g[t] ** (1 / ANIOS) - 1) * 100, 1) for t in o[:CUANTOS]}, "grupo": sorted(g)}


def anotar(carpeta: Path, fecha: str, x: dict) -> bool:
    """Una por mes. Si ya está, no se toca (así no se puede elegir después de ver el resultado)."""
    d = carpeta / "anotaciones"; d.mkdir(parents=True, exist_ok=True); p = d / f"{fecha[:7]}.json"
    if p.exists(): return False
    p.write_text(json.dumps({"fecha": fecha, "anotado": ahora().isoformat(timespec="minutes"), "version": VERSION, **x}, ensure_ascii=False), encoding="utf-8"); return True


def canasta(S: dict, ts: list[str], dias: list[str]) -> dict | None:
    """Comprada al primer día de `dias` y vendida al último, en partes iguales."""
    cs, fin = [], 0
    for t in ts:
        s = S.get(t) or []; fs = [f for f, _ in s]; k = [bisect_right(fs, d) - 1 for d in dias]
        if not s or k[0] < 0 or (date.fromisoformat(dias[0]) - date.fromisoformat(fs[k[0]])).days > 7: continue
        fin += (date.fromisoformat(dias[-1]) - date.fromisoformat(fs[k[-1]])).days > 7; cs.append([s[i][1] / s[k[0]][1] for i in k])
    if not cs: return None
    v = [mean(c) for c in zip(*cs)]; tope, cae = 1.0, 0.0
    for x in v: tope = max(tope, x); cae = min(cae, x / tope - 1)
    return {"papeles": len(cs), "gana": round((v[-1] * (1 - COSTO) - 1) * 100, 2), "cae": round(cae * 100, 1), "dejaron_de_cotizar": fin}


def medir(c: dict, S: dict, cal: list[str]) -> dict:
    """Los plazos cumplidos y cómo viene hasta hoy (informa). `cal`: ruedas de Nueva York."""
    i = bisect_right(cal, c["fecha"]); o = {"fecha": c["fecha"]}
    for k, h in [*((str(h), h) for h in PLAZOS), ("hasta_hoy", min(len(cal) - 1 - i, PLAZOS[-1]))]:
        if h < 1 or i + h >= len(cal): continue
        d = cal[i:i + h + 1]; a, b = canasta(S, c["elegidas"], d), canasta(S, c["grupo"], d)
        if a and b and a["papeles"] >= CUANTOS * .7: o[k] = {"ruedas": h, "elegidas": a, "grupo": b, "diferencia": round(a["gana"] - b["gana"], 2)}
    return o


def veredicto(dif: list[float]) -> dict:
    b = [mean(dif[i:i + 12]) for i in range(0, len(dif) - 11, 12)]; n = len(b); r = {"anotaciones": len(dif), "pruebas": n, "promedio": round(mean(dif), 2) if dif else None}
    if n < BLOQUES: return {**r, "estado": "PRONTO", "texto": f"Es pronto: {n} de {BLOQUES} pruebas de un año"}
    me, er = mean(b), stdev(b) / n ** .5; est = "NO FUNCIONA" if me <= 0 else "CONFIRMA" if me >= 2 * er else "SIGUE"
    return {**r, "estado": est, "texto": {"NO FUNCIONA": "No funciona", "CONFIRMA": "Se confirma: revisar antes de usarla", "SIGUE": "A favor, sin alcanzar la vara"}[est]}


def informe(carpeta: Path, S: dict, cal: list[str]) -> dict:
    co = [c for p in sorted((carpeta / "anotaciones").glob("*.json")) if (c := json.loads(p.read_text(encoding="utf-8")))["version"] == VERSION]
    ms = [medir(c, S, cal) for c in co]; v = veredicto([m["252"]["diferencia"] for m in ms if "252" in m]); u = co[-1]; n = lambda x: f"{x:+.1f}".replace(".", ",")
    md = [f"# Las ganadoras de 6 años, en sombra ({u['fecha']})", "", "No son recomendaciones: con la historia no se confirmó que convenga comprarlas.", "", f"**Las 10 de este mes:** {', '.join(u['elegidas'])} (entre {len(u['grupo'])} CEDEARs).", "", f"**Resultado:** {v['texto']}.", "",
          "Ganancia en dólares con comisión y peor caída, de las 10 y de todo el grupo:", "", "| Anotada | Plazo | Las 10 | El grupo | Diferencia |", "|---|---|---|---|---|"]
    for m in ms[-24:]:
        for k, et in (("63", "3 meses"), ("126", "6 meses"), ("252", "12 meses"), ("hasta_hoy", "hasta hoy")):
            if k in m and not (k == "hasta_hoy" and "252" in m): md.append(f"| {m['fecha']} | {et} | {n(m[k]['elegidas']['gana'])}% ({n(m[k]['elegidas']['cae'])}%) | {n(m[k]['grupo']['gana'])}% ({n(m[k]['grupo']['cae'])}%) | {n(m[k]['diferencia'])} |")
    x = {"actualizado": ahora().isoformat(timespec="minutes"), "version": VERSION, "ultima": {k: u[k] for k in ("fecha", "elegidas", "ganaron_por_anio_pct")}, "anotaciones": len(co), "veredicto": v, "medidas": ms}
    (carpeta / "informe.json").write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8"); (carpeta / "INFORME.md").write_text("\n".join(md) + "\n", encoding="utf-8"); return x


def main(carpeta):
    carpeta = Path(carpeta); hoy = ahora().date(); baja = lambda t: serie(gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), hoy.isoformat()); cal = [f for f, _ in baja("SPY")]
    if not cal or (hoy - date.fromisoformat(cal[-1])).days > 6: raise SystemExit("datos viejos")
    viejos = {t for p in (carpeta / "anotaciones").glob("*.json") for t in json.loads(p.read_text(encoding="utf-8"))["grupo"]}; xs = sorted(set(universo()) | viejos); u = set(universo())
    with ThreadPoolExecutor(6) as ex: S = {t: s for t, s in zip(xs, ex.map(baja, xs)) if s}
    x = elegir({t: s for t, s in S.items() if t in u}, cal[-1])
    if len(x["grupo"]) < 150: raise SystemExit(f"pocos papeles: {len(x['grupo'])}")
    nueva = anotar(carpeta, cal[-1], x); r = informe(carpeta, S, cal); print("rueda", cal[-1], "nueva", nueva, "grupo", len(x["grupo"]), json.dumps(r["ultima"], ensure_ascii=False), json.dumps(r["veredicto"], ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
