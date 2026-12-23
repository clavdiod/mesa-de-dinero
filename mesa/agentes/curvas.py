"""Dólar, tasas e inflación esperada (12/11). Pedido de Clau tras ver El Dashboard: sumar lo que le falta a la mesa para
decidir en pesos.

- Banda cambiaria: el techo se actualiza todos los días con la inflación de dos meses atrás (noviembre usa la de septiembre).
  Qué tan cerca está el dólar mayorista (A3500) del techo.
- Dólar futuro (A3): cuánta devaluación espera el mercado mes a mes.
- Bonos CER: tasa real; contra una LECAP de plazo parecido da la INFLACIÓN QUE ESPERA EL MERCADO (breakeven).
- Tasas de referencia: TAMAR, BADLAR, plazo fijo.
Con eso, la pregunta de los pesos: ¿la LECAP le gana a la devaluación esperada? ¿y a la inflación?
Solo información para decidir: no vota.
"""
from __future__ import annotations

import bisect
from datetime import date, timedelta


def _m(d: date) -> tuple[int, int]:
    return d.year, d.month


def techo_banda(hoy: date, ancla_fecha: str, ancla_techo: float, inflacion: dict[str, float]) -> float | None:
    """Desde el techo del último día de un mes (ancla), se actualiza día a día con la inflación de dos meses atrás.
    inflacion: {'AAAA-MM-..': % mensual}."""
    infl = {k[:7]: v for k, v in inflacion.items()}
    d, techo = date.fromisoformat(ancla_fecha), float(ancla_techo)
    while d < hoy:
        d2 = d + timedelta(days=1)
        y, m = _m(d2)
        ref = f"{y if m > 2 else y - 1}-{(m - 2 - 1) % 12 + 1:02d}"
        pi = infl.get(ref)
        if pi is None:  # sin el dato todavía: el último conocido
            pi = infl[max(infl)] if infl else 0
        dias_mes = ((date(y + (m == 12), m % 12 + 1, 1)) - date(y, m, 1)).days
        techo *= (1 + pi / 100) ** (1 / dias_mes)
        d = d2
    return round(techo, 2)


def _cer_en(cer: dict[str, float], d: date, habiles_antes: int = 10) -> float | None:
    """CER de 10 días hábiles antes (aprox.: se saltean fines de semana)."""
    k, x = 0, d
    while k < habiles_antes:
        x -= timedelta(days=1)
        if x.weekday() < 5:
            k += 1
    fs = sorted(cer)
    i = bisect.bisect_right(fs, x.isoformat()) - 1
    return cer[fs[i]] if i >= 0 else None


# ---------- tabla CER (23/12, idea de ChuchoTriz; aprobada por Clau como información) ----------
# Prueba con la historia (24/06 a 23/12/2026, 12 bonos sin cupón, 6 tramos de un mes): comprar los más baratos contra la curva NO
# rindió más que el promedio. El barato contra sus VECINOS de plazo les ganó 13 de 15 veces, pero por 0,46% promedio: no paga una
# rotación (1,2%). Sirve para elegir entre dos CER parecidos si ya se va a comprar. No vota ni propone.
DESVIO_CER = 0.3        # puntos de TIR contra los vecinos (el mismo corte de la prueba)
DIAS_MIN_DESVIO = 60    # más corto que esto, un centavo de precio mueve mucho la TIR


def tabla_cer(reales: list[dict], historia: dict | None = None, hoy: str | None = None) -> list[dict]:
    """TIR real, duración modificada y desvío (en puntos) contra la TIR interpolada entre el vecino más corto y el más largo.
    Los que no operaron hoy se muestran, pero no se comparan ni sirven de vecinos. Las puntas quedan sin desvío."""
    filas = []
    for b in reales or []:
        r = b["tir_real_pct_exacta"] if b.get("tir_real_pct_exacta") is not None else b["tir_real_pct"]
        prev = [x for x in (historia or {}).get(b["ticker"], []) if not hoy or x[0] < hoy]
        filas.append({"ticker": b["ticker"], "vence": b["vence"], "dias": b["dias"], "precio": b["precio"], "tir_real_pct": round(r, 2), "_r": r,
                      "duracion": round(b["dias"] / 365 / (1 + r / 100), 2), "opero": b.get("volumen") is None or b["volumen"] > 0,
                      "desvio": None, "estado": "sin_comparar",
                      "cambio_tir": round(r - prev[-1][3], 2) if prev else None, "cambio_desde": prev[-1][0] if prev else None})
    filas.sort(key=lambda x: x["dias"])
    ok = [f for f in filas if f["opero"] and f["dias"] >= DIAS_MIN_DESVIO]
    for i in range(1, len(ok) - 1):
        a, f, c = ok[i - 1], ok[i], ok[i + 1]
        if c["dias"] == a["dias"]:
            continue
        w = (f["dias"] - a["dias"]) / (c["dias"] - a["dias"])
        f["desvio"] = round(f["_r"] - (a["_r"] * (1 - w) + c["_r"] * w), 2)
        f["estado"] = "barato" if f["desvio"] >= DESVIO_CER else "caro" if f["desvio"] <= -DESVIO_CER else "normal"
    for f in filas:
        del f["_r"]
    return filas


def sumar_historia(historia: dict | None, reales: list[dict], hoy: str, maximo: int = 400) -> dict:
    """{ticker: [[fecha, precio, valor técnico, TIR real %], ...]}. Una fila por rueda; si el cierre corre dos veces, queda la última.
    Va en su propia clave y NO en el índice de velas: ese lo recorren los demás analistas y no tienen que empezar a mirar estos bonos."""
    out = {k: list(v) for k, v in (historia or {}).items()}
    for b in reales or []:
        if b.get("volumen") is not None and b["volumen"] <= 0:
            continue  # no operó: el precio es viejo
        s = [x for x in out.get(b["ticker"], []) if x[0] != hoy]
        s.append([hoy, b["precio"], b["valor_tecnico"], b.get("tir_real_pct_exacta", b["tir_real_pct"])])
        out[b["ticker"]] = sorted(s)[-maximo:]
    return out


def armar(hoy: date, bcra: dict, futuros: list[dict], cer_bonos: list[dict], cer: dict[str, float],
          lecaps: list[dict], inflacion: dict[str, float], banda_cfg: dict, rem_12m: float | None = None) -> dict:
    a3500 = (bcra.get("a3500") or {}).get("valor")
    out = {"fecha": hoy.isoformat(), "lineas": []}
    # banda
    techo = techo_banda(hoy, banda_cfg["ancla_fecha"], banda_cfg["ancla_techo"], inflacion) if banda_cfg else None
    if techo and a3500:
        dist = (techo / a3500 - 1) * 100
        out["banda"] = {"a3500": a3500, "techo": techo, "distancia_pct": round(dist, 1)}
        ar = lambda x, d=2: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        out["lineas"].append(f"Dólar mayorista {ar(a3500)} y techo de la banda {ar(techo)}: le queda {ar(dist, 1)}% para llegar al techo."
                             + (" Cerca del techo: más presión sobre bonos y acciones." if dist < 5 else " Lejos del techo: el BCRA no necesita intervenir."))
    # dólar futuro
    fut = []
    for f in futuros or []:
        dias = (date.fromisoformat(f["vence"]) - hoy).days
        if dias < 5 or not a3500:
            continue
        r = f["precio"] / a3500
        fut.append({**f, "dias": dias, "devaluacion_total_pct": round((r - 1) * 100, 2), "devaluacion_mensual_pct": round((r ** (30 / dias) - 1) * 100, 2),
                    "tna_pct": round((r - 1) * 365 / dias * 100, 1)})
    out["futuros"] = fut
    # bonos CER: tasa real
    reales = []
    cer_hoy = _cer_en(cer, hoy)
    for b in cer_bonos or []:
        em, vt = date.fromisoformat(b["emision"]), date.fromisoformat(b["vence"])
        c_em = _cer_en(cer, em)
        dias = (vt - hoy).days
        if not (c_em and cer_hoy) or dias < 20:
            continue
        valor = 100 * cer_hoy / c_em
        t = dias / 365
        r = (valor / b["precio"]) ** (1 / t) - 1
        reales.append({**b, "dias": dias, "valor_tecnico": round(valor, 2), "tir_real_pct": round(r * 100, 1), "tir_real_pct_exacta": round(r * 100, 3),
                       "tem_real_pct": round(((1 + r) ** (1 / 12) - 1) * 100, 2)})
    out["cer"] = sorted(reales, key=lambda x: x["vence"])
    # inflación que espera el mercado: LECAP contra CER de plazo parecido
    pares = []
    for le in lecaps or []:
        cerca = min(reales, key=lambda x: abs(x["dias"] - le["dias"]), default=None)
        if cerca and abs(cerca["dias"] - le["dias"]) <= 75:
            be = ((1 + le["tem"] / 100) / (1 + cerca["tem_real_pct"] / 100) - 1) * 100
            pares.append({"lecap": le["ticker"], "cer": cerca["ticker"], "vence": le["vence"], "tem_lecap": le["tem"],
                          "tem_real_cer": cerca["tem_real_pct"], "inflacion_implicita_mensual": round(be, 2)})
    out["breakeven"] = pares
    rem_m = ((1 + rem_12m / 100) ** (1 / 12) - 1) * 100 if rem_12m else None
    if pares:
        p = pares[len(pares) // 2]
        out["lineas"].append(f"Inflación que espera el mercado: {p['inflacion_implicita_mensual']:.1f}% por mes (LECAP {p['lecap']} contra CER {p['cer']})."
                             .replace(".", ",", 1)
                             + (f" Los economistas (REM) esperan {rem_m:.1f}% por mes.".replace(".", ",", 1) if rem_m else "")
                             + " Si creés que la inflación va a ser MÁS alta que eso, conviene el CER; si más baja, la LECAP.")
    # pesos contra dólar: la LECAP le gana a la devaluación esperada?
    if lecaps and fut:
        le = min(lecaps, key=lambda x: abs(x["dias"] - 90))
        fu = min(fut, key=lambda x: abs(x["dias"] - le["dias"]))
        dif = le["tem"] - fu["devaluacion_mensual_pct"]
        out["carry"] = {"lecap": le["ticker"], "tem": le["tem"], "futuro": fu["contrato"], "devaluacion_mensual": fu["devaluacion_mensual_pct"], "diferencia": round(dif, 2)}
        out["lineas"].append(f"Pesos contra dólar: la LECAP {le['ticker']} paga {le['tem']:.2f}% por mes y el dólar futuro {fu['contrato']} descuenta {fu['devaluacion_mensual_pct']:.2f}% de devaluación por mes: "
                             .replace(".", ",")
                             + ("quedarse en pesos rinde más, si el dólar no se dispara por encima de lo esperado." if dif > 0.3 else
                                "es casi lo mismo: no hay premio por quedarse en pesos." if dif > -0.3 else "el mercado espera más devaluación que la tasa: conviene dolarizarse."))
    tasas = {k: (bcra.get(k) or {}).get("valor") for k in ("tamar", "badlar", "plazo_fijo")}
    out["tasas"] = tasas
    if any(tasas.values()):
        out["lineas"].append("Tasas de referencia (anual): " + ", ".join(f"{n} {v:.1f}%".replace(".", ",") for n, v in
                                                                          (("TAMAR", tasas["tamar"]), ("BADLAR", tasas["badlar"]), ("plazo fijo", tasas["plazo_fijo"])) if v) + ".")
    return out
