"""Ratios entre pares con bandas móviles (21/12/2026, idea copiada del Monitor de Ratios de Matriz).

Un ratio es el precio de un papel dividido el de otro parecido: ALUA/TXAR (dos industriales), GD30/AL30 (el mismo bono
con ley de Nueva York y ley local), AL30/AL30D (el dólar MEP que deja el AL30). Los dos papeles se mueven juntos casi
siempre, así que lo que importa es si el ratio se fue lejos de lo normal:

- Banda móvil: media de las últimas `ventana` ruedas ± `desvios` desvíos estándar del ratio (bandas de Bollinger).
- Arriba de la banda de arriba: el primero está CARO contra el segundo (o el segundo barato). Si tenés el primero, es
  momento de mirar rotar al segundo sin cambiar de tema. Abajo de la banda de abajo: al revés.
- Percentil del año: dónde está el ratio de hoy contra el último año (0 = el más bajo, 100 = el más alto).
- Prueba con la historia: de las veces que el ratio salió de la banda, cuántas volvió a la media en 20 ruedas.

Es un DATO para los analistas (debate, revisión, dólar MEP): no vota ni propone compras por sí solo.
Históricos: los del caché de la mesa (velas diarias); el cierre siembra una vez los que faltan (MAE, data912, IOL).
"""
from __future__ import annotations

import math
import statistics as st

from ..nucleo.config import config

GRUPOS = {"acciones": "Acciones", "bonos": "Bonos", "dolar": "Dólar", "cedears": "CEDEARs"}

# Pares por defecto (se pueden cambiar en config/mesa.yaml, sección `ratios`).
PARES_DEFECTO = {
    "acciones": [["ALUA", "TXAR", "Aluminio contra acero"], ["GGAL", "BMA", "Bancos"], ["BBAR", "BMA", "Bancos"],
                 ["YPFD", "PAMP", "Petróleo y energía"], ["TGSU2", "TGNO4", "Transporte de gas"], ["CEPU", "PAMP", "Generadoras"]],
    "bonos": [["GD30", "AL30", "Ley NY contra ley local (2030)"], ["GD35", "AL35", "Ley NY contra ley local (2035)"],
              ["GD38", "AE38", "Ley NY contra ley local (2038)"], ["GD41", "AL41", "Ley NY contra ley local (2041)"]],
    "dolar": [["AL30", "AL30D", "Dólar MEP con AL30"], ["GD30", "GD30D", "Dólar MEP con GD30"],
              ["AL30D", "AL30C", "Canje: cable contra MEP"]],
    "cedears": [["QQQ", "SPY", "Tecnológicas contra el S&P 500"], ["NVDA", "AMD", "Chips"], ["GOOGL", "META", "Publicidad digital"]],
}


def cfg() -> dict:
    c = config().get("ratios") or {}
    return {"ventana": int(c.get("ventana", 20)), "desvios": float(c.get("desvios", 2.0)),
            "anio": int(c.get("ruedas_anio", 250)), "grafico": int(c.get("ruedas_grafico", 60)),
            "vuelta": int(c.get("ruedas_vuelta", 20)), "pares": c.get("pares") or PARES_DEFECTO}


def tickers(pares: dict | None = None) -> list[str]:
    """Todos los papeles que hacen falta para los ratios (el cierre les siembra historia si no tienen)."""
    out = []
    for lista in (pares or cfg()["pares"]).values():
        for p in lista:
            out += [str(p[0]).upper(), str(p[1]).upper()]
    return list(dict.fromkeys(out))


def _ar(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _ok(x) -> float | None:
    try:
        v = float(x)
        return v if v > 0 and math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _sig(x: float, n: int = 5) -> float:
    """Redondeo a `n` cifras significativas (el gráfico viaja en ui/estado: que pese poco)."""
    return float(f"{x:.{n}g}") if x else 0.0


def serie(velas_a: list[dict], velas_b: list[dict], hoy: str | None = None) -> list[tuple[str, float]]:
    """Ratio de cierre por fecha, solo en las ruedas donde operaron los dos (sin la de hoy: esa la pone el panel)."""
    b = {v["fecha"]: _ok(v.get("cierre")) for v in velas_b or [] if v.get("fecha")}
    out = []
    for v in velas_a or []:
        f, ca = v.get("fecha"), _ok(v.get("cierre"))
        cb = b.get(f)
        if f and ca and cb and f != hoy:
            out.append((f, ca / cb))
    out.sort()
    return out


def _banda(valores: list[float], k: float) -> tuple[float, float, float, float]:
    m = st.mean(valores)
    d = st.pstdev(valores) if len(valores) > 1 else 0.0
    return m, d, m + k * d, m - k * d


def vuelta_a_la_media(valores: list[float], ventana: int, k: float, ruedas: int) -> dict:
    """Prueba con la historia: cada vez que el ratio SALIÓ de la banda (la rueda anterior estaba adentro), ¿volvió a la media
    móvil dentro de `ruedas` ruedas? Cuenta los casos con tiempo suficiente para saberlo."""
    casos = volvio = 0
    dias = []
    adentro_antes = True
    for i in range(ventana, len(valores)):
        m, d, sup, inf = _banda(valores[i - ventana:i], k)
        x = valores[i]
        afuera = d > 0 and (x > sup or x < inf)
        if afuera and adentro_antes and i + ruedas < len(valores):
            casos += 1
            arriba = x > sup
            for j in range(1, ruedas + 1):
                mj = st.mean(valores[i + j - ventana:i + j])
                if (valores[i + j] <= mj) if arriba else (valores[i + j] >= mj):
                    volvio += 1
                    dias.append(j)
                    break
        adentro_antes = not afuera
    return {"casos": casos, "volvio": volvio, "pct": round(volvio / casos * 100) if casos else None,
            "ruedas_mediana": st.median(dias) if dias else None, "plazo": ruedas}


def lectura(z: float | None, a: str, b: str, grupo: str) -> tuple[str, str]:
    """(estado, frase). estado: caro / barato / normal / sin_datos (siempre del PRIMERO contra el segundo)."""
    if z is None:
        return "sin_datos", "Sin historia suficiente para armar la banda."
    if grupo == "dolar" and b.endswith("D") and b[:-1] == a:
        if z > 0 and abs(z) >= 1:
            return ("caro" if z >= 2 else "normal"), ("El dólar MEP está caro contra las últimas semanas: no es buen momento para comprar dólares (sí para vender)."
                                                      if z >= 2 else "El dólar MEP está algo arriba de lo normal de las últimas semanas.")
        if z < 0 and abs(z) >= 1:
            return ("barato" if z <= -2 else "normal"), ("El dólar MEP está barato contra las últimas semanas: buen momento para comprar dólares."
                                                         if z <= -2 else "El dólar MEP está algo abajo de lo normal de las últimas semanas.")
        return "normal", "El dólar MEP está en su rango normal de las últimas semanas."
    if grupo == "dolar" and b.endswith("C"):
        if z >= 2:
            return "caro", "El canje (cable contra MEP) está alto contra las últimas semanas: pasar de MEP a cable sale más caro que lo normal."
        if z <= -2:
            return "barato", "El canje (cable contra MEP) está bajo contra las últimas semanas: buen momento para pasar de MEP a cable."
        return "normal", "El canje entre cable y MEP está en su rango normal."
    if z >= 2:
        return "caro", f"{a} está caro contra {b}: el ratio pasó la banda de arriba. Si tenés {a}, mirá rotar a {b}."
    if z <= -2:
        return "barato", f"{a} está barato contra {b}: el ratio pasó la banda de abajo. Si tenés {b}, mirá rotar a {a}."
    if abs(z) >= 1:
        return "normal", f"{a} está algo {'caro' if z > 0 else 'barato'} contra {b}, todavía adentro de la banda."
    return "normal", f"{a} y {b} están en su relación normal."


def calcular_par(a: str, b: str, velas_a: list[dict], velas_b: list[dict], precio_a: float | None, precio_b: float | None,
                 grupo: str, nombre: str = "", hoy: str | None = None, c: dict | None = None) -> dict:
    c = {**cfg(), **(c or {})}
    a, b = a.upper(), b.upper()
    s = serie(velas_a, velas_b, hoy)
    vals = [r for _, r in s]
    vivo = None
    pa, pb = _ok(precio_a), _ok(precio_b)
    if pa and pb:
        vivo = pa / pb
        # si el precio de hoy viene en otra escala que la historia (cada 100 contra cada 1), se usa el último cierre
        if vals and not (0.5 <= vivo / vals[-1] <= 2):
            vivo = None
    actual = vivo if vivo is not None else (vals[-1] if vals else None)
    out = {"id": f"{a}/{b}", "a": a, "b": b, "grupo": grupo, "nombre": nombre, "ratio": round(actual, 6) if actual else None,
           "en_vivo": vivo is not None, "ruedas": len(vals)}
    k, w = c["desvios"], c["ventana"]
    if actual is None or len(vals) < w:
        estado, frase = lectura(None, a, b, grupo)
        return {**out, "estado": estado, "texto": frase}
    m, d, sup, inf = _banda(vals[-w:], k)
    z = (actual - m) / d if d > 0 else 0.0
    anio = vals[-c["anio"]:]
    pctl = round(sum(1 for x in anio if x <= actual) / len(anio) * 100)
    estado, frase = lectura(z, a, b, grupo)
    # gráfico: últimas ruedas con su banda de ese día + el punto de hoy
    graf = []
    todos = vals + ([actual] if vivo is not None else [])
    fechas = [f for f, _ in s] + ([hoy or "hoy"] if vivo is not None else [])
    for i in range(max(w, len(todos) - c["grafico"]), len(todos)):
        mi, _, si, ii = _banda(todos[i - w:i], k)
        graf.append([fechas[i], _sig(todos[i]), _sig(mi), _sig(si), _sig(ii)])
    prueba = vuelta_a_la_media(vals, w, k, c["vuelta"])
    out.update({"media": round(m, 6), "banda_sup": round(sup, 6), "banda_inf": round(inf, 6), "z": round(z, 2),
                "vs_media_pct": round((actual / m - 1) * 100, 2), "percentil_anio": pctl, "estado": estado, "texto": frase,
                "prueba": prueba, "grafico": graf})
    if estado in ("caro", "barato") and prueba["casos"] >= 3:
        out["texto"] += (f" En la historia, {prueba['volvio']} de {prueba['casos']} veces que salió de la banda volvió a la media "
                         f"en menos de {prueba['plazo']} ruedas.")
    return out


def calcular(velas_de, precio_de, hoy: str | None = None, c: dict | None = None) -> dict:
    """Todos los pares de la config. velas_de(tk) -> velas diarias; precio_de(tk) -> último precio del panel (o None)."""
    c = {**cfg(), **(c or {})}
    grupos = {}
    for g, lista in c["pares"].items():
        filas = []
        for p in lista:
            a, b = str(p[0]).upper(), str(p[1]).upper()
            try:
                filas.append(calcular_par(a, b, velas_de(a), velas_de(b), precio_de(a), precio_de(b), g,
                                          p[2] if len(p) > 2 else "", hoy, c))
            except Exception as e:  # un par roto no tira los demás
                print(f"[ratios] {a}/{b}: {e}")
        grupos[g] = filas
    extremos = [f for fs in grupos.values() for f in fs if f.get("estado") in ("caro", "barato")]
    return {"fecha": hoy, "ventana": c["ventana"], "desvios": c["desvios"], "grupos": grupos,
            "nombres": {g: GRUPOS.get(g, g) for g in grupos},
            "extremos": [f["id"] for f in sorted(extremos, key=lambda f: -abs(f.get("z") or 0))]}


def de_papel(r: dict | None, tk: str) -> list[dict]:
    """Los pares donde aparece el papel (con datos)."""
    tk = (tk or "").upper()
    return [f for fs in ((r or {}).get("grupos") or {}).values() for f in fs
            if tk in (f.get("a"), f.get("b")) and f.get("estado") not in (None, "sin_datos")]


def dato(r: dict | None, tk: str) -> list[str]:
    """Frases para el expediente de un papel (debate, supervisor): cómo está contra sus pares."""
    out = []
    for f in de_papel(r, tk):
        quien = f["a"] if f["a"] == tk.upper() else f["b"]
        otro = f["b"] if quien == f["a"] else f["a"]
        z = f.get("z") or 0
        if quien == f["b"]:
            z = -z  # el segundo está al revés del ratio
        if f["grupo"] == "dolar":
            continue  # los pares de dólar son del MEP, no del papel
        if abs(z) < 1:
            txt = f"Ratio {f['id']}: {quien} en su relación normal con {otro}"
        else:
            txt = (f"Ratio {f['id']}: {quien} {'caro' if z > 0 else 'barato'} contra {otro} "
                   f"({'fuera de' if abs(z) >= 2 else 'adentro de'} la banda de {cfg()['ventana']} ruedas")
            txt += f", percentil {f.get('percentil_anio')} del año)"
            pr = f.get("prueba") or {}
            if abs(z) >= 2 and pr.get("casos", 0) >= 3:
                txt += f"; volvió a la media {pr['volvio']} de {pr['casos']} veces"
        out.append(txt + ".")
    return out


def mep_historia(r: dict | None) -> dict | None:
    """Para el ranking del dólar MEP: dónde está hoy el MEP (AL30/AL30D) y el canje contra su historia."""
    fs = ((r or {}).get("grupos") or {}).get("dolar") or []
    mep = next((f for f in fs if f.get("b") == f.get("a", "") + "D" and f.get("estado") != "sin_datos"), None)
    if not mep:
        return None
    canje = next((f for f in fs if str(f.get("b", "")).endswith("C") and f.get("estado") != "sin_datos"), None)
    out = {"par": mep["id"], "mep": mep["ratio"], "media": mep.get("media"), "banda_sup": mep.get("banda_sup"),
           "banda_inf": mep.get("banda_inf"), "z": mep.get("z"), "percentil_anio": mep.get("percentil_anio"),
           "vs_media_pct": mep.get("vs_media_pct"), "estado": mep.get("estado"), "texto": mep.get("texto")}
    out["texto"] += (f" Hoy ${_ar(mep['ratio'])} contra una media de ${_ar(mep['media'])} en {cfg()['ventana']} ruedas"
                     f" (banda ${_ar(mep['banda_inf'])} a ${_ar(mep['banda_sup'])}); percentil {mep.get('percentil_anio')} del año.")
    if canje and canje.get("ratio"):
        brecha = (canje["ratio"] - 1) * 100
        out["canje_pct"] = round(brecha, 2)
        out["canje_percentil"] = canje.get("percentil_anio")
        out["canje_texto"] = (f"El cable está {_ar(abs(brecha))}% {'arriba' if brecha >= 0 else 'abajo'} del MEP "
                              f"(percentil {canje.get('percentil_anio')} del año).")
    return out
