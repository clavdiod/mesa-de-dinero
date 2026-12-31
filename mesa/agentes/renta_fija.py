"""33. Renta fija para cobrar: ONs y bonos en dólares con pagos periódicos, con el cronograma completo.

- Universo: las ONs y soberanos que cotizan en dólares MEP (línea D) en BYMA, con puntas de compra y venta.
- Cronograma: los flujos oficiales de MAE (A3 Mercados), cada 100 nominales originales (renta + amortización).
  Los soberanos, del archivo de flujos de la mesa.
- Para cada uno se calcula, con el precio de venta de hoy (lo que pagarías):
  * TIR: lo que rinde por año si lo tenés hasta el final y cobrás todo.
  * Cuántas veces paga por año, cuándo es el próximo pago y cuándo vence.
  * Cuánto cobrás en cada fecha con US$ 1.000 invertidos.
- Se proponen solo los que: vencen entre 6 meses y 6 años (ONs en dólares, hasta 7), pagan al menos cada 6 meses, tienen una TIR razonable
  (entre 3% y 16%: más de eso el mercado está avisando que duda de que pague), diferencia entre compra y venta de 2%
  o menos, y sin una baja de calificación reciente. Uno por emisor, para no concentrar.
- 29/12: cada ON en dólares se compara con las parecidas (plazo similar; mismo sector si hay al menos 3). Si rinde 2 puntos
  o más que la mediana de esas, se avisa y va al final: más TIR suele ser más riesgo. Se muestra la ley y el mínimo de compra.
- No pasa por el Comité: es otro tipo de inversión (para cobrar, no para vender más caro).
"""
from __future__ import annotations

from datetime import date, timedelta
from math import ceil

MIN_TIR, MAX_TIR = 3.0, 16.0
MAX_ANIOS_ON = 7.0      # ONs en dólares (los soberanos siguen en 6)
MAX_ANIOS_PRO = 9.0     # 31/12: bonos de provincias (Santa Fe, Córdoba y San Juan vencen en 2034 y 2035)
PLAZO_PARECIDO = 1.5    # años de duration de diferencia para considerarlas parecidas
RINDE_DEMASIADO = 2.0   # puntos de TIR sobre la mediana de las parecidas


def minimos() -> dict[str, int]:
    """Lámina mínima por ON (config/ons_minimos.yaml), solo las confirmadas."""
    import yaml
    from ..nucleo.config import RAIZ
    d = yaml.safe_load((RAIZ / "config" / "ons_minimos.yaml").read_text(encoding="utf-8")) or {}
    return {str(k).upper(): int(v) for k, v in (d.get("minimos") or {}).items()}


def minimos_provincias() -> dict[str, int]:
    """31/12: mínimo de compra de los bonos de provincias (clave: ticker en pesos, ej. SFD34). Solo los confirmados."""
    import yaml
    from ..nucleo.config import RAIZ
    d = yaml.safe_load((RAIZ / "config" / "ons_minimos.yaml").read_text(encoding="utf-8")) or {}
    return {str(k).upper(): int(v) for k, v in (d.get("provincias") or {}).items()}


def comparar_parecidas(ons: list[dict]) -> None:
    """Le agrega a cada ON 'parecidas': contra cuántas se comparó, la TIR mediana de esas y si rinde demasiado. De a otros emisores."""
    from statistics import median
    for x in ons:
        otras = [y for y in ons if y["emisor"] != x["emisor"] and y.get("duration") is not None and x.get("duration") is not None
                 and abs(y["duration"] - x["duration"]) <= PLAZO_PARECIDO]
        mismo = [y for y in otras if x.get("sector") and y.get("sector") == x["sector"]]
        grupo = mismo if len(mismo) >= 3 else otras
        if len(grupo) < 3:  # con menos de 3 no hay con qué comparar
            x["parecidas"] = None
            continue
        med = round(median(y["tir"] for y in grupo), 2)
        dif = round(x["tir"] - med, 2)
        x["parecidas"] = {"n": len(grupo), "mediana": med, "diferencia": dif, "mismo_sector": grupo is mismo, "demasiado": dif >= RINDE_DEMASIADO}


def _habil(d: date) -> date:
    """Si cae fin de semana o día sin rueda (04/12: los de config, ej. 7 y 8/12), pasa al próximo hábil."""
    from ..nucleo.reloj import siguiente_habil
    return siguiente_habil(d)


def liquidacion(hoy: date) -> date:
    """Las compras liquidan en 24 hs (T+1)."""
    return _habil(hoy + timedelta(days=1))


def futuros(flujos: list[dict], liq: date) -> list[dict]:
    out = []
    for f in flujos or []:
        try:
            d = _habil(date.fromisoformat(str(f["fecha"])[:10]))
        except (ValueError, KeyError):
            continue
        i, a = float(f.get("interes") or 0), float(f.get("amortizacion") or 0)
        if d > liq:  # con renta 0 también: en las de tasa variable el cupón todavía no se conoce
            out.append({"fecha": d.isoformat(), "renta": round(i, 4), "amortizacion": round(a, 4), "total": round(i + a, 4), "a_definir": not (i or a)})
    return sorted(out, key=lambda x: x["fecha"])


def tir(fl: list[dict], precio: float, liq: date) -> float | None:
    """TIR efectiva anual (%) que iguala los pagos futuros con el precio (cada 100 nominales originales)."""
    if not fl or not precio or precio <= 0:
        return None
    ts = [((date.fromisoformat(f["fecha"]) - liq).days / 365.0, f["total"]) for f in fl]

    def vpn(r: float) -> float:
        return sum(c / (1 + r) ** t for t, c in ts) - precio
    lo, hi = -0.5, 3.0
    if vpn(lo) * vpn(hi) > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if vpn(lo) * vpn(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2 * 100, 2)


def duration(fl: list[dict], r: float, liq: date) -> float | None:
    """Años promedio que tardás en recuperar la plata (Macaulay)."""
    ts = [((date.fromisoformat(f["fecha"]) - liq).days / 365.0, f["total"]) for f in fl]
    pv = [(t, c / (1 + r / 100) ** t) for t, c in ts]
    tot = sum(v for _, v in pv)
    return round(sum(t * v for t, v in pv) / tot, 2) if tot else None


def frecuencia(flujos: list[dict]) -> str:
    """Cada cuánto paga, mirando la distancia entre pagos (incluye los ya pagados)."""
    fs = sorted({str(f["fecha"])[:10] for f in flujos if f.get("fecha")})
    if len(fs) < 2:
        return "pago único al vencimiento"
    gaps = sorted((date.fromisoformat(b) - date.fromisoformat(a)).days for a, b in zip(fs, fs[1:]))
    g = gaps[len(gaps) // 2]
    # 11/12 (BAO27: feb, abr, jun, oct): si más de un pago se aparta mucho del resto, las fechas no son parejas
    # (uno solo puede ser el primer cupón corto o largo)
    if sum(1 for x in gaps if abs(x - g) > 0.35 * g) > 1:
        return "irregular"
    return ("mensual" if g <= 40 else "trimestral" if g <= 100 else "cuatrimestral" if g <= 130 else "semestral" if g <= 200
            else "anual" if g <= 400 else "irregular")


def tipo_tasa(desc: str) -> str:
    d = (desc or "").upper()
    if any(k in d for k in ("TAMAR", "BADLAR", "BAD+", "BAD ", "VARIABLE", "TASA VAR")):
        return "variable"
    if "DUAL" in d:
        return "dual"
    if any(k in d for k in ("CER", "UVA", "AJUST")):
        return "cer"
    if "LINK" in d:
        return "dólar linked"
    return "fija"


def analizar(tk: str, precio: float, flujo: dict, liq: date) -> dict | None:
    fl = futuros(flujo.get("flujos") or [], liq)
    if not fl:
        return None
    r = tir(fl, precio, liq)
    # 11/12: la descripción no siempre dice la tasa (BAO27 = "Serie I - 2025"); BYMA la trae aparte (estructura e índice)
    tt = tipo_tasa(" ".join(str(flujo.get(k) or "") for k in ("descripcion", "estructura", "indice")))
    # tasa variable: los cupones futuros todavía no se conocen (dependen de la TAMAR/Badlar): la TIR con los conocidos
    # no sirve; se informa lo que rinde el próximo cupón llevado a un año
    var_txt = None
    if tt in ("variable", "dual") and (r is None or sum(1 for f in fl if f["renta"] == 0) >= len(fl) - 1):
        fr = frecuencia(flujo.get("flujos") or [])
        n = {"mensual": 12, "trimestral": 4, "cuatrimestral": 3, "semestral": 2, "anual": 1}.get(fr, 0)
        if n and fl[0]["renta"]:
            r = round(fl[0]["renta"] * n / precio * 100, 2)
            var_txt = f"tasa variable: el próximo cupón, llevado a un año, rinde ~{r:.1f}%; los siguientes cambian con la tasa"
    if r is None:
        return None
    if tt in ("variable", "dual") and not var_txt:
        var_txt = "tasa variable: la TIR usa la tasa de hoy; si la tasa baja, los próximos cupones van a ser más chicos"
    ultimo = fl[-1]["fecha"]
    anio = (liq + timedelta(days=365)).isoformat()
    pagos_anio = sum(1 for f in fl if f["fecha"] <= anio and (f["renta"] > 0 or f.get("a_definir")))
    renta_anio = round(sum(f["renta"] for f in fl if f["fecha"] <= anio), 2)
    return {"ticker": tk, "descripcion": flujo.get("descripcion") or flujo.get("emisor") or "", "precio": precio, "tir": r,
            "duration": duration(fl, r, liq), "vence": ultimo, "anios": round((date.fromisoformat(ultimo) - liq).days / 365, 1),
            "pagos_por_anio": pagos_anio, "renta_anual_c100": renta_anio,
            "renta_actual_pct": round(renta_anio / precio * 100, 2) if precio else None,
            "proximo": fl[0], "cronograma": fl, "fuente": flujo.get("fuente") or "flujos de la mesa",
            "frecuencia": frecuencia(flujo.get("flujos") or []), "tasa": tt, "tasa_txt": var_txt}


def ejemplo(x: dict, monto: float = 1000.0, liq: date | None = None) -> dict:
    """Con US$ monto: cuántos nominales comprás y cuánto cobrás en cada fecha."""
    lam = int(x.get("lamina_minima") or 1)
    vn = int(monto / (x["precio"] / 100) // lam * lam)  # múltiplo del mínimo; 0 si no alcanza
    pagos = [{"fecha": f["fecha"], "renta": round(vn * f["renta"] / 100, 2), "amortizacion": round(vn * f["amortizacion"] / 100, 2),
              "total": round(vn * f["total"] / 100, 2), "a_definir": f.get("a_definir")} for f in x["cronograma"]]
    return {"monto": monto, "nominales": vn, "pagos": pagos, "cobras_total": round(sum(p["total"] for p in pagos), 2),
            "cobras_12m": round(sum(p["total"] for p in pagos if p["fecha"] <= ((liq or date.today()) + timedelta(days=365)).isoformat()), 2),
            "costo": round(vn * x["precio"] / 100, 2)}


def _riesgo(t: float) -> str:
    if t < 7:
        return "bajo: el mercado confía en que paga (por eso rinde menos)"
    if t < 10:
        return "medio"
    return "alto: rinde más porque el mercado duda más"


def _emisor(desc: str, tk: str) -> str:
    d = (desc or "").upper().replace("O.N.", "").replace("ON ", "").strip()
    return (d.split()[0] if d else tk[:3])


def proponer(panel: dict, flujos: dict, soberanos: dict, hoy: date, malas: set[str] | None = None,
             tengo: set[str] | None = None, n_ons: int = 10, n_sob: int = 2) -> dict:
    """panel: {tk: [ultimo, var, compra, venta, grupo]}. flujos: {tk: {...MAE}}. soberanos: flujos_bonos()."""
    liq = liquidacion(hoy)
    malas, tengo = malas or set(), tengo or set()
    lams, lams_pro = minimos(), minimos_provincias()
    cand = []
    for tk, p in panel.items():
        if not p or len(p) < 5 or p[4] not in ("ons", "soberanos", "bonos") or not tk.endswith("D"):
            continue
        # 31/12: bonos de provincias, aparte de los del Tesoro (BYMA los marca "pro"; en data912 vienen en el grupo "bonos")
        pro = p[4] != "ons" and str((soberanos.get(tk) or {}).get("segmento") or "") == "pro"
        if p[4] == "bonos" and not pro:
            continue
        ult, compra, venta = p[0], p[2], p[3]
        if not compra or not venta or not (30 <= venta <= 130):
            continue
        spread = (venta - compra) / venta * 100
        if spread > 2:
            continue
        base = tk[:-1]
        f = (soberanos.get(tk) or soberanos.get(base)) if p[4] != "ons" else (flujos.get(tk) or flujos.get(base + "O"))
        if not f or not f.get("flujos"):
            continue
        mon = str(f.get("moneda") or "USD").upper()
        if p[4] == "ons" and mon not in ("USD", "U$S", "DOLARES", "DÓLARES", "US$", "DOLAR MEP", "USD MEP"):
            continue  # la línea D de una ON en pesos o dólar linked no paga dólares
        x = analizar(tk, float(venta), f, liq)
        if not x:
            continue
        x.update(grupo="provincias" if pro else p[4], compra=compra, spread_pct=round(spread, 2), riesgo=_riesgo(x["tir"]),
                 emisor=("Tesoro Nacional" if p[4] == "soberanos" else _emisor(x["descripcion"], tk)), ya_tenes=base in tengo or tk in tengo,
                 ley=f.get("ley"), sector=f.get("sector"), lamina_minima=lams.get(base) if p[4] == "ons" else None)
        if pro:
            b = f.get("base") or tk
            x.update(base=b, emisor=str(f.get("emisor") or b), descripcion=f"Provincia: {str(f.get('emisor') or b).title()}", lamina_minima=lams_pro.get(b),
                     tir_byma=f.get("tir"), residual=round(sum(q["amortizacion"] for q in x["cronograma"]), 4), ya_tenes=bool({b, tk, base} & tengo))
        x["motivos_fuera"] = [m for m, c in (
            (f"vence en {x['anios']} años", not (0.5 <= x["anios"] <= (MAX_ANIOS_PRO if pro else MAX_ANIOS_ON if p[4] == "ons" else 6))),
            (f"pago {x['frecuencia']}", x["frecuencia"] in ("anual", "pago único al vencimiento", "irregular")),
            (f"TIR {x['tir']}% fuera de rango", not (MIN_TIR <= x["tir"] <= MAX_TIR)),
            ("calificación en baja", tk in malas or base in malas)) if c]
        cand.append(x)
    # ---- en pesos: ONs y bonos que pagan pesos (línea O / sin sufijo), con su cronograma de MAE ----
    for tk, p in panel.items():
        if not p or len(p) < 5 or p[4] not in ("ons", "letras", "soberanos", "bonos") or tk.endswith(("D", "C")):
            continue
        compra, venta = p[2], p[3]
        f = flujos.get(tk)
        if not compra or not venta or not f or not f.get("flujos") or str(f.get("moneda") or "").upper() not in ("ARS", "$", "PESOS"):
            continue
        if not (20 <= venta <= 400):  # cotiza cada 100 nominales
            continue
        spread = (venta - compra) / venta * 100
        if spread > 3:
            continue
        x = analizar(tk, float(venta), f, liq)
        if not x or x["tasa"] == "cer":  # CER: el cronograma de MAE no trae el ajuste por inflación; la TIR saldría mal
            continue
        x.update(grupo="pesos", compra=compra, spread_pct=round(spread, 2), riesgo="en pesos: compará con la inflación esperada",
                 emisor=_emisor(x["descripcion"], tk), ya_tenes=tk in tengo, moneda="ARS")
        x["motivos_fuera"] = [m for m, c in ((f"vence en {x['anios']} años", not (0.15 <= x["anios"] <= 5)),
                                             (f"TIR {x['tir']}% fuera de rango", not (5 <= x["tir"] <= 120)),
                                             ("calificación en baja", tk in malas)) if c]
        cand.append(x)
    ok = [x for x in cand if not x["motivos_fuera"]]
    comparar_parecidas([x for x in ok if x["grupo"] == "ons"])
    def mejores(g: str, n: int) -> list[dict]:
        vistos, out = set(), []
        for x in sorted((y for y in ok if y["grupo"] == g), key=lambda y: (bool((y.get("parecidas") or {}).get("demasiado")), -y["tir"])):
            if x["emisor"] in vistos:
                continue
            vistos.add(x["emisor"])
            # US$ 1.000, o lo que cueste el mínimo si es más
            monto = 1_000_000.0 if g == "pesos" else max(1000.0, float(ceil((x.get("lamina_minima") or 1) * x["precio"] / 100)))
            out.append({**x, "ejemplo": ejemplo(x, monto, liq=liq)})
            if len(out) >= n:
                break
        return out
    return {"fecha": hoy.isoformat(), "liquida": liq.isoformat(), "analizados": len(cand), "aptos": len(ok),
            "ons": mejores("ons", n_ons), "soberanos": mejores("soberanos", n_sob), "pesos": mejores("pesos", 5),
            "provincias": mejores("provincias", 6), "provincias_mias": [x for x in cand if x["grupo"] == "provincias" and x["ya_tenes"]],
            "ons_aptas": [{"tir": x["tir"], "duration": x["duration"]} for x in ok if x["grupo"] == "ons"],
            "pesos_vistos": [{k: x.get(k) for k in ("ticker", "descripcion", "precio", "tir", "frecuencia", "tasa", "vence", "motivos_fuera")} for x in cand if x["grupo"] == "pesos"]}


# ---------- LECAP y BONCAP: tasa fija en pesos, pago único al vencimiento ----------
def lecaps(panel: dict, tabla: dict, hoy: date, inflacion_12m: float | None = None) -> list[dict]:
    """tabla: {ticker: {vence, valor_final}} (config/lecaps.yaml). Con el precio de venta de hoy: TEM (por mes) y TIR (por año).
    inflacion_12m: inflación esperada para los próximos 12 meses (REM del BCRA, %), para comparar."""
    liq = liquidacion(hoy)
    inf_m = ((1 + inflacion_12m / 100) ** (1 / 12) - 1) * 100 if inflacion_12m else None
    out = []
    for tk, d in (tabla or {}).items():
        p = panel.get(tk)
        if not p or not p[3] or not p[2]:
            continue
        venta, vf = float(p[3]), float(d["valor_final"])
        vence = date.fromisoformat(str(d["vence"]))
        dias = (vence - liq).days
        if dias < 7 or venta <= 0 or vf <= venta:
            continue
        tem = ((vf / venta) ** (30 / dias) - 1) * 100
        tirv = ((vf / venta) ** (365 / dias) - 1) * 100
        x = {"ticker": tk, "tipo": d.get("tipo") or "LECAP", "precio": venta, "valor_final": vf, "vence": vence.isoformat(), "dias": dias,
             "tem": round(tem, 2), "tir": round(tirv, 1), "frecuencia": "pago único al vencimiento", "grupo": "lecap",
             "spread_pct": round((venta - p[2]) / venta * 100, 2)}
        if inf_m is not None:
            x["inflacion_mensual_esperada"] = round(inf_m, 2)
            x["le_gana"] = round(tem - inf_m, 2)
        vn = int(1_000_000 / (venta / 100))
        x["ejemplo"] = {"monto": 1_000_000, "nominales": vn, "costo": round(vn * venta / 100), "cobras": round(vn * vf / 100),
                        "ganas": round(vn * (vf - venta) / 100)}
        out.append(x)
    return sorted(out, key=lambda y: y["vence"])


def actualizar_letras(almacen, panel: dict, hoy: date, base: dict, maximo: int = 15) -> tuple[dict, list[str]]:
    """Suma solas las LECAP/BONCAP nuevas que aparecen en el panel, con su ficha de BYMA (emisión, vencimiento, tasa).
    base: config/lecaps.yaml (manual, manda). Devuelve (tabla vigente, letras sin tasa publicada)."""
    from ..datos import byma
    guard = almacen.get("renta_fija/letras") or {}
    hoy_s = hoy.isoformat()
    guard = {k: v for k, v in guard.items() if str(v.get("vence", "9999")) >= hoy_s}  # las vencidas se borran
    nuevas = [tk for tk, p in panel.items() if byma.LETRA.match(tk) and p and p[3] and tk not in base
              and (tk not in guard or (not guard[tk].get("valor_final") and guard[tk].get("revisado", "") < (hoy - timedelta(days=7)).isoformat()))]
    for tk in nuevas[:maximo]:
        d = byma.letra(tk)
        if d:
            guard[tk] = {**d, "revisado": hoy_s}
    almacen.put("renta_fija/letras", guard)
    tabla = {**{k: v for k, v in guard.items() if v.get("valor_final")}, **{k: v for k, v in (base or {}).items() if str(v.get("vence")) >= hoy_s}}
    sin_tasa = sorted(k for k, v in guard.items() if not v.get("valor_final") and k not in tabla)
    return tabla, sin_tasa
