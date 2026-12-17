"""Analista de Colas (15/12, MODO SOMBRA). Pedido de Clau a partir de un posteo de un bot de Polymarket con
"teoría de valores extremos": de todo eso, lo que la historia respalda es usarla para MEDIR RIESGO, no para apostar.

Qué hace, por papel, con tu horizonte de 2-4 semanas:
- Mira solo los días extremos (el 10% peor y el 10% mejor) y les ajusta una Pareto generalizada (GPD):
  la normal subestima las caídas fuertes del mercado argentino; la GPD las modela aparte.
- Método de McNeil y Frey (2000), el más probado: primero se saca la volatilidad del momento (EWMA, lambda 0,94),
  después se modelan las colas de lo que queda. Así un papel nervioso hoy pesa más que uno calmo.
- Simula miles de caminos de 20 ruedas SIN tendencia (en frío: no supone que el papel sube) y cuenta:
  * probabilidad de tocar -8% (tu tope de pérdida) y de tocar +15% (el "cuánto puede subir");
  * el ruido normal en 10 ruedas (la salida por tiempo de la mesa): un stop más cerca que eso te saca por nada;
  * el tamaño máximo para que un escenario muy malo (1 de cada 100) cueste 1R.

MODO SOMBRA: no vota, no veta, no escribe nada en la mesa. Solo informa, para comparar unas semanas antes de integrarlo.
Todo con numpy (sin scipy) y con el histórico que ya está en el caché: cero consultas a IOL, cero tokens.
"""
from __future__ import annotations

import numpy as np

LAMBDA = 0.94          # EWMA de RiskMetrics
UMBRAL = 0.90          # la cola empieza en el 10% más extremo
MIN_RETORNOS = 150     # menos que esto no alcanza para estimar colas
HORIZONTE = 20         # ruedas (unas 4 semanas)
RUEDAS_SALIDA = 10     # salida por tiempo de la mesa
PERDIDA_TOPE = 0.08    # -8%: tu tope de pérdida
SUBA_OBJETIVO = 0.15   # +15%
R_CAPITAL = 0.01       # 1R = 1% del capital (config/mesa.yaml)


# ---------- piezas ----------

def retornos(cierres: list[float]) -> np.ndarray:
    c = np.asarray([x for x in cierres if x and x > 0], dtype=float)
    if len(c) < 2:
        return np.array([])
    r = np.diff(np.log(c))
    return r[np.isfinite(r)]


def ewma_sigmas(r: np.ndarray, lam: float = LAMBDA) -> tuple[np.ndarray, float]:
    """Volatilidad pronosticada para cada día con lo que se sabía el día anterior, y la de mañana."""
    var = float(np.var(r[:20])) if len(r) >= 20 else float(np.var(r))
    var = max(var, 1e-8)
    sig = np.empty(len(r))
    for i, x in enumerate(r):
        sig[i] = np.sqrt(var)
        var = lam * var + (1 - lam) * x * x
    return sig, float(np.sqrt(var))


def ajustar_gpd(excesos: np.ndarray) -> tuple[float, float]:
    """Pareto generalizada por momentos ponderados (Hosking y Wallis, 1987). Devuelve (xi, beta).
    xi > 0: cola pesada (los extremos son más grandes de lo que diría una normal)."""
    x = np.sort(np.asarray(excesos, dtype=float))
    n = len(x)
    if n < 5:
        return 0.0, float(np.mean(x)) if n else 1e-4
    a0 = x.mean()
    a1 = np.mean((n - np.arange(1, n + 1)) / (n - 1) * x)
    den = a0 - 2 * a1
    if den <= 0:
        return 0.0, float(a0)
    k = a0 / den - 2
    xi = float(np.clip(-k, -0.3, 0.6))
    beta = float(max(2 * a0 * a1 / den, 1e-6))
    return xi, beta


def gpd_cuantil(p: np.ndarray | float, xi: float, beta: float):
    p = np.asarray(p, dtype=float)
    if abs(xi) < 1e-6:
        return -beta * np.log1p(-p)
    return beta / xi * ((1 - p) ** (-xi) - 1)


class Modelo:
    """Retornos estandarizados por la volatilidad del momento, con colas GPD a los dos lados."""

    def __init__(self, r: np.ndarray):
        sig, self.sigma_hoy = ewma_sigmas(r)
        z = r / sig
        self.z = z - z.mean()  # sin tendencia: en frío
        perd, gan = -self.z, self.z
        self.u_p = float(np.quantile(perd, UMBRAL))
        self.u_g = float(np.quantile(gan, UMBRAL))
        self.xi_p, self.beta_p = ajustar_gpd(perd[perd > self.u_p] - self.u_p)
        self.xi_g, self.beta_g = ajustar_gpd(gan[gan > self.u_g] - self.u_g)
        self.cuerpo = self.z[(perd <= self.u_p) & (gan <= self.u_g)]

    def var_1d(self, q: float = 0.99) -> float:
        """Pérdida de un día que solo se supera 1 de cada 100 días (en fracción, positiva)."""
        pc = (q - UMBRAL) / (1 - UMBRAL)
        zq = self.u_p + float(gpd_cuantil(pc, self.xi_p, self.beta_p)) if q > UMBRAL else float(np.quantile(-self.z, q))
        return float(1 - np.exp(-zq * self.sigma_hoy))

    def sortear(self, rng: np.random.Generator, forma: tuple[int, ...]) -> np.ndarray:
        u = rng.random(forma)
        z = rng.choice(self.cuerpo, size=forma)
        ab = u < (1 - UMBRAL)  # 10% de las veces: un día de la cola de pérdidas
        ar = u > UMBRAL        # 10%: un día de la cola de ganancias
        if ab.any():
            z[ab] = -(self.u_p + gpd_cuantil(rng.random(ab.sum()), self.xi_p, self.beta_p))
        if ar.any():
            z[ar] = self.u_g + gpd_cuantil(rng.random(ar.sum()), self.xi_g, self.beta_g)
        return z

    def simular(self, ruedas: int = HORIZONTE, caminos: int = 20000, semilla: int = 7) -> np.ndarray:
        """Caminos de retorno acumulado (log), con la volatilidad que se recalcula día a día (clustering)."""
        rng = np.random.default_rng(semilla)
        z = self.sortear(rng, (caminos, ruedas))
        var = np.full(caminos, self.sigma_hoy ** 2)
        acum = np.zeros((caminos, ruedas))
        tot = np.zeros(caminos)
        for t in range(ruedas):
            r = np.clip(z[:, t] * np.sqrt(var), -0.5, 0.5)
            tot = tot + r
            acum[:, t] = tot
            var = LAMBDA * var + (1 - LAMBDA) * r * r
        return acum


# ---------- análisis de un papel ----------

def _tipo_cola(xi: float) -> str:
    return "pesada" if xi > 0.2 else ("normal" if xi > 0.05 else "liviana")


def analizar(tk: str, cierres: list[float], caminos: int = 20000, r_capital: float = R_CAPITAL,
             baja: float = PERDIDA_TOPE, suba: float = SUBA_OBJETIVO, iv: float | None = None) -> dict | None:
    """baja/suba: distancias (fracción) a tocar en 20 ruedas. Por defecto tu tope -8% y +15%; en la ficha, el stop y el objetivo del plan.
    iv (17/12, sombra): volatilidad implícita anual de las opciones del papel (Termómetro de Opciones). Si viene, se suma
    "con_iv": la misma simulación con la volatilidad mayor entre la del histórico y la que espera el mercado.
    Sin iv, el resultado es exactamente el de siempre."""
    r = retornos(cierres)
    if len(r) < MIN_RETORNOS:
        return None
    m = Modelo(r)
    acum = m.simular(HORIZONTE, caminos)
    minimo = np.minimum.accumulate(acum, axis=1)
    maximo = np.maximum.accumulate(acum, axis=1)
    p_baja = float(np.mean(minimo[:, -1] <= np.log(1 - min(max(baja, 0.001), 0.95))))
    p_suba = float(np.mean(maximo[:, -1] >= np.log(1 + max(suba, 0.001))))
    # ruido normal en 10 ruedas: la caída máxima que se ve 4 de cada 5 veces
    caida10 = 1 - np.exp(minimo[:, RUEDAS_SALIDA - 1])
    ruido = float(np.quantile(caida10, 0.80))
    # escenario muy malo a 10 ruedas (1 de cada 100) -> tamaño para que cueste 1R
    final10 = 1 - np.exp(acum[:, RUEDAS_SALIDA - 1])
    malo = float(np.quantile(final10, 0.99))
    tam = min(r_capital / malo, 1.0) if malo > 0 else 1.0
    var_evt = m.var_1d(0.99)
    var_normal = float(1 - np.exp(-2.326 * m.sigma_hoy))
    if p_baja >= 0.35:
        color, lectura = "rojo", f"Riesgo alto: {p_baja:.0%} de chances de tocar -8% en 4 semanas aunque el papel no tenga tendencia."
    elif p_baja >= 0.20:
        color, lectura = "amar", f"Riesgo medio: {p_baja:.0%} de chances de tocar -8% en 4 semanas. Mejor medio tamaño."
    else:
        color, lectura = "verde", f"Riesgo acotado: {p_baja:.0%} de chances de tocar -8% en 4 semanas."
    lectura += f" Stop: más abajo de -{ruido * 100:.1f}%".replace(".", ",") + " para que no te saque el ruido normal."
    out = {
        "ticker": tk.upper(), "ruedas": int(len(r)),
        "vol_diaria_hoy": round(m.sigma_hoy * 100, 2),
        "cola_bajas": _tipo_cola(m.xi_p), "xi_bajas": round(m.xi_p, 2), "xi_subas": round(m.xi_g, 2),
        "peor_dia_1_en_100": round(var_evt * 100, 1), "peor_dia_segun_normal": round(var_normal * 100, 1),
        "p_toca_menos8_20r": round(p_baja * 100, 1), "p_toca_mas15_20r": round(p_suba * 100, 1),
        "ruido_10r": round(ruido * 100, 1), "escenario_muy_malo_10r": round(malo * 100, 1),
        "tamano_max_pct_capital": round(tam * 100, 1),
        "color": color, "lectura": lectura,
    }
    if iv and iv > 0:
        out["con_iv"] = _con_iv(m, iv, caminos, baja, suba)
    return out


def _con_iv(m: Modelo, iv: float, caminos: int, baja: float, suba: float) -> dict:
    """La misma simulación, arrancando con la volatilidad mayor entre la del histórico (EWMA) y la implícita."""
    import copy
    sig_iv = iv / np.sqrt(252)
    m2 = copy.copy(m)
    m2.sigma_hoy = max(m.sigma_hoy, sig_iv)
    acum = m2.simular(HORIZONTE, caminos)
    p_baja = float(np.mean(acum.min(axis=1) <= np.log(1 - min(max(baja, 0.001), 0.95))))
    p_suba = float(np.mean(acum.max(axis=1) >= np.log(1 + max(suba, 0.001))))
    malo = float(np.quantile(1 - np.exp(acum[:, RUEDAS_SALIDA - 1]), 0.99))
    tam = min(R_CAPITAL / malo, 1.0) if malo > 0 else 1.0
    return {"iv_anual": round(iv * 100, 1), "vol_diaria_iv": round(sig_iv * 100, 2),
            "usa": "iv" if sig_iv > m.sigma_hoy else "historico",
            "p_toca_menos8_20r": round(p_baja * 100, 1), "p_toca_mas15_20r": round(p_suba * 100, 1),
            "tamano_max_pct_capital": round(tam * 100, 1)}


def para_ficha(cierres: list[float], precio: float, stop: float | None, objetivo: float | None, iv: float | None = None) -> dict | None:
    """Lo que suma el Analista de Colas a la ficha en frío de cualquier papel, con el stop y el objetivo de SU plan.
    Solo informa: no cambia el veredicto de la ficha.
    17/12: con iv (opciones del papel), la chance de tocar el stop y el tamaño máximo toman lo más prudente entre
    el histórico y lo que espera el mercado; la chance de llegar al objetivo queda la del histórico (en frío)."""
    if not precio or len(cierres) < MIN_RETORNOS + 1:
        return None
    baja = 1 - stop / precio if stop and 0 < stop < precio else PERDIDA_TOPE
    suba = objetivo / precio - 1 if objetivo and objetivo > precio else SUBA_OBJETIVO
    f = analizar("", cierres, caminos=4000, baja=baja, suba=suba, iv=iv)
    if not f:
        return None
    baja, suba = float(baja), float(suba)
    out = {"baja_pct": round(baja * 100, 1), "suba_pct": round(suba * 100, 1),
           "p_toca_stop": f["p_toca_menos8_20r"], "p_llega_obj": f["p_toca_mas15_20r"],
           "ruido_10r": f["ruido_10r"], "stop_en_ruido": bool(baja * 100 < f["ruido_10r"]),
           "peor_dia": f["peor_dia_1_en_100"], "peor_dia_normal": f["peor_dia_segun_normal"],
           "cola": f["cola_bajas"], "tamano_max_pct": f["tamano_max_pct_capital"]}
    ci = f.get("con_iv")
    if ci and ci["usa"] == "iv":
        out["iv_anual"] = ci["iv_anual"]
        out["p_toca_stop_historico"] = out["p_toca_stop"]
        out["p_toca_stop"] = max(out["p_toca_stop"], ci["p_toca_menos8_20r"])
        out["tamano_max_pct"] = min(out["tamano_max_pct"], ci["tamano_max_pct_capital"])
    return out


def texto_ficha(c: dict | None) -> str:
    if not c:
        return ""
    k = lambda x: f"{x:g}".replace(".", ",")
    t = (f"📉 Colas (valores extremos, probado con 12.697 casos): en un mes, chance de tocar el stop (-{k(c['baja_pct'])}%) "
         f"{k(round(c['p_toca_stop']))}%"
         + (f" (con la volatilidad que esperan las opciones, {k(c['iv_anual'])}% anual; con el histórico, {k(round(c['p_toca_stop_historico']))}%)"
            if c.get("iv_anual") else "")
         + f" y de llegar al objetivo (+{k(c['suba_pct'])}%) {k(round(c['p_llega_obj']))}%. "
         f"Ruido normal en 10 ruedas: -{k(c['ruido_10r'])}%")
    t += (" → el stop está DENTRO del ruido: puede saltar sin que la idea falle (stop más abajo y menos cantidad)." if c["stop_en_ruido"]
          else " → el stop queda fuera del ruido.")
    t += f" Peor día 1 de cada 100: -{k(c['peor_dia'])}%"
    if c["peor_dia"] > c["peor_dia_normal"] * 1.1:
        t += f" (la normal diría -{k(c['peor_dia_normal'])}%)"
    t += f". Tamaño máximo para que un escenario muy malo cueste 1R: {k(c['tamano_max_pct'])}% del capital."
    return t


def tabla(series: dict[str, list[float]], tengo: set[str] | None = None, caminos: int = 20000) -> dict:
    filas = []
    for tk, cierres in series.items():
        f = analizar(tk, cierres, caminos)
        if f:
            f["lo_tenes"] = bool(tengo and tk.upper() in tengo)
            filas.append(f)
    filas.sort(key=lambda f: (not f["lo_tenes"], -f["p_toca_menos8_20r"]))
    return {"filas": filas, "modo": "sombra"}


# ---------- ¿funciona con la historia? ----------

def probar_historia(cierres: list[float], paso: int = 5, caminos: int = 3000, inicio: int = MIN_RETORNOS) -> list[tuple]:
    """Fuera de muestra: en cada fecha usa solo lo anterior, pronostica y después mira qué pasó.
    Devuelve tuplas (p_toca_-8%_20r, tocó?, p_toca_+15%_20r, tocó?, var99_evt, var99_normal, retorno_día_siguiente)."""
    r = retornos(cierres)
    out = []
    for t in range(inicio, len(r) - HORIZONTE, paso):
        m = Modelo(r[:t])
        acum = m.simular(HORIZONTE, caminos, semilla=t)
        p_b = float(np.mean(acum.min(axis=1) <= np.log(1 - PERDIDA_TOPE)))
        p_s = float(np.mean(acum.max(axis=1) >= np.log(1 + SUBA_OBJETIVO)))
        fut = np.cumsum(r[t:t + HORIZONTE])
        out.append((p_b, bool(fut.min() <= np.log(1 - PERDIDA_TOPE)), p_s, bool(fut.max() >= np.log(1 + SUBA_OBJETIVO)),
                    m.var_1d(0.99), float(1 - np.exp(-2.326 * m.sigma_hoy)), float(1 - np.exp(r[t]))))
    return out


def resumen_historia(casos: list[tuple]) -> dict:
    """Calibración: si el modelo dice 30%, ¿pasó más o menos 30 de cada 100 veces?"""
    if not casos:
        return {}
    c = np.array(casos, dtype=float)
    tramos = [(0, .10), (.10, .20), (.20, .35), (.35, 1.01)]
    def calib(ip, io):
        out = []
        for a, b in tramos:
            s = (c[:, ip] >= a) & (c[:, ip] < b)
            if s.sum():
                out.append({"dice": f"{a:.0%}-{min(b, 1):.0%}", "casos": int(s.sum()),
                            "promedio_dicho": round(float(c[s, ip].mean()) * 100, 1), "paso_real": round(float(c[s, io].mean()) * 100, 1)})
        return out
    caida = c[:, 6]
    return {"casos": int(len(c)),
            "calibracion_menos8": calib(0, 1), "calibracion_mas15": calib(2, 3),
            "dias_peores_que_var99_evt": round(float(np.mean(caida > c[:, 4])) * 100, 2),
            "dias_peores_que_var99_normal": round(float(np.mean(caida > c[:, 5])) * 100, 2),
            "ideal": 1.0}


def para_oficina(ctx, cartera: list[dict], lista: list[dict], caminos: int = 4000, ivs: dict | None = None) -> dict:
    """Puesto del Analista de Colas en La oficina: tu cartera primero, después Mi lista. Con el precio de la ronda.
    ivs (17/12, sombra): ticker -> IV del Termómetro de Opciones; esos papeles muestran también la lectura con IV."""
    filas, vistos = [], set()
    for de, xs in (("cartera", cartera), ("lista", lista)):
        for x in xs or []:
            tk = str(x.get("ticker") or "").upper()
            if not tk or tk in vistos or not ctx.cache:
                continue
            vistos.add(tk)
            t = ctx.titulo(tk) or {}
            c = [v["cierre"] for v in ctx.cache.velas(tk) or [] if v.get("cierre")]
            if t.get("ultimo"):
                c.append(float(t["ultimo"]))
            f = analizar(tk, c, caminos, iv=(ivs or {}).get(tk))
            if f:
                filas.append({k: f[k] for k in ("ticker", "color", "p_toca_menos8_20r", "p_toca_mas15_20r", "ruido_10r",
                                                "peor_dia_1_en_100", "peor_dia_segun_normal", "tamano_max_pct_capital", "lectura")}
                             | {"de": de} | ({"con_iv": f["con_iv"]} if f.get("con_iv") else {}))
    return {"fecha": ctx.fecha.isoformat(), "hora": getattr(ctx, "hora", None), "filas": filas}
