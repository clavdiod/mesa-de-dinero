"""Caché de históricos. Regla: 1) mirar lo guardado, 2) pedir solo lo que falta, 3) guardar.

- Una rueda cerrada nunca se vuelve a pedir.
- Las velas diarias se arman gratis al cierre con el panel de la última ronda (sin consultas extra).
- La carga inicial por ticker se hace UNA vez con el historial de IOL.
"""
from __future__ import annotations

import time
from datetime import date, timedelta

from ..nucleo.config import config
from ..nucleo.reloj import ahora


SPLITS_COMUNES = [2, 3, 4, 5, 10, 20, 25, 50, 100]


def ajustar_splits(velas: list[dict]) -> list[str]:
    """Desdoblamientos (y agrupamientos): si entre dos ruedas seguidas el precio salta 3 veces o más y el salto
    coincide con un split común (±12%), los precios anteriores se ajustan para que la serie sea comparable.
    Devuelve qué ajustó. Sin esto, máximos, soportes, RSI y la ficha en frío dan cualquier cosa."""
    hechos = []
    for i in range(len(velas) - 1, 0, -1):
        a = velas[i - 1].get("cierre")
        # 17/12 (SNDK seguía "-88,5% en 20 ruedas"): la vela del 20/11 tenía la apertura vieja (de antes del cambio de ratio)
        # y el cierre nuevo; mirando solo la apertura no se veía el salto. Se prueba con la apertura y con el cierre.
        cands = [b for b in (velas[i].get("apertura"), velas[i].get("cierre")) if b]
        hallado = None
        for b in cands if a else []:
            bruto = a / b
            inv = bruto < 1
            x = 1 / bruto if inv else bruto
            if x < 3:
                continue
            r = min(SPLITS_COMUNES, key=lambda c: abs(c / x - 1))
            # 11/12 (SNDK): el cambio de ratio 10:1 del CEDEAR del 20/11 vino con una rueda de -8% y daba 9,2 veces: con
            # ±8% no se ajustaba y la fuerza relativa la daba "-89% en 20 ruedas". Saltar 3 veces en un día no pasa sin split.
            if abs(r / x - 1) <= 0.12:
                hallado = (r, inv)
                break
        if not hallado:
            continue
        r, inv = hallado
        f = 1 / r if inv else r
        ci = velas[i].get("cierre")
        for k in ("apertura", "maximo", "minimo"):  # la misma vela con datos de antes del cambio (apertura vieja)
            if ci and velas[i].get(k) and max(velas[i][k] / ci, ci / velas[i][k]) >= 3:
                velas[i][k] = round(velas[i][k] / f, 4)
        for v in velas[:i]:
            for k in ("maximo", "cierre", "apertura", "minimo"):
                if v.get(k):
                    v[k] = round(v[k] / f, 4)
            if v.get("volumen"):
                v["volumen"] = v["volumen"] * f
        hechos.append(f"{velas[i].get('fecha')} {'1:' if inv else ''}{r}{'' if inv else ':1'}")
    return hechos


class CacheHistorico:
    def __init__(self, almacen, iol=None):
        self.almacen = almacen
        self.iol = iol
        self._mem: dict[str, list[dict]] = {}
        self._sucio: set[str] = set()
        self._lotes: dict[str, dict] = {}
        self._sin_hist: dict[str, set[str]] = {}   # clave del día -> papeles sin historial
        self._sin_hist_pend: set[str] = set()
        self._sin_hist_t: float | None = None
        self.indice = almacen.get("cache/indice") or {}

    # Los historiales se guardan agrupados por la primera letra del ticker ("lotes"): el cierre escribe
    # como mucho ~26 claves por día en vez de una por papel (Cloudflare KV gratis: ~1.000 escrituras/día).
    @staticmethod
    def lote_de(ticker: str) -> str:
        return f"cache/lote/{ticker.upper()[:1] or '_'}"

    def _clave(self, ticker: str) -> str:  # formato viejo (un papel por clave): solo para migrar
        return f"cache/diario/{ticker.upper()}"

    def _lote(self, ticker: str) -> dict:
        k = self.lote_de(ticker)
        if k not in self._lotes:
            self._lotes[k] = self.almacen.get(k) or {}
        return self._lotes[k]

    def velas(self, ticker: str) -> list[dict]:
        t = ticker.upper()
        if t not in self._mem:
            lote = self._lote(t)
            if t in lote:
                self._mem[t] = lote[t]
            elif t in self.indice:  # todavía en el formato viejo: se lee una vez y pasa al lote
                v = self.almacen.get(self._clave(t)) or []
                self._mem[t] = v
                if v:
                    lote[t] = v
                    self._sucio.add(t)
            else:
                self._mem[t] = []
            if ajustar_splits(self._mem[t]):  # 04/11: YPFD y MIRG mezclaban precios de antes y después del split
                self._sucio.add(t)
        return self._mem[t]

    def cierres(self, ticker: str) -> list[float]:
        return [v["cierre"] for v in self.velas(ticker) if v.get("cierre")]

    def asegurar_cedear(self, ticker: str, precio_hoy_ars: float) -> list[dict]:
        """CEDEARs: IOL no da su historial diario, así que se arma gratis con el precio en EE.UU. × CCL.
        21/12: si hoy ya se intentó y no hubo historial (ANT: Nasdaq no contestaba), no se vuelve a pedir en el día."""
        velas = self.velas(ticker)
        if velas or not precio_hoy_ars:
            return velas
        t = ticker.upper()
        clave = f"cache/sin_historial/{ahora().date().isoformat()}"
        if clave not in self._sin_hist:
            self._sin_hist[clave] = set(self.almacen.get(clave) or [])
        if t in self._sin_hist[clave]:
            return velas
        from .gratis import historial_cedear
        self.agregar(ticker, historial_cedear(ticker, precio_hoy_ars)[:-1], fuente="eeuu_x_ccl")  # hoy lo pone el panel
        velas = self.velas(ticker)
        if not velas:
            self._sin_hist[clave].add(t)
            self._sin_hist_pend.add(clave)
            if self._sin_hist_t is None or time.monotonic() - self._sin_hist_t > 5:
                self._guardar_sin_historial()
        return velas

    def _guardar_sin_historial(self) -> None:
        """22/12: el cierre se cayó con un 500 por escribir esta clave varias veces por segundo (KV: 1 por segundo
        y por clave). Se escribe espaciado, el resto va en guardar(), y si falla no tira nada: es solo un ahorro."""
        self._sin_hist_t = time.monotonic()
        for clave in sorted(self._sin_hist_pend):
            try:
                self.almacen.put(clave, sorted(self._sin_hist[clave]))
                self._sin_hist_pend.discard(clave)
            except Exception as ex:
                print(f"[cache] sin_historial: {ex}")

    def asegurar_mae(self, ticker: str, minimo: int = 20) -> bool:
        """Carga el historial desde nuestro histórico de cierres de MAE (gratis). Precio de MAE, no de BYMA:
        las diferencias suelen ser chicas (mediana < 1%) y alcanzan para tendencias y soportes."""
        if not hasattr(self, "_mae_idx"):
            self._mae_idx = set(self.almacen.get("mae/indice") or [])
        if ticker.upper() not in self._mae_idx:
            return False
        if not hasattr(self, "_mae_hist"):
            hoy = ahora().date()
            self._mae_hist = {}
            for a in (str(hoy.year - 1), str(hoy.year)):
                for tk, s in (self.almacen.get(f"mae/hist/{a}") or {}).items():
                    self._mae_hist.setdefault(tk, {}).update(s)
        s = self._mae_hist.get(ticker.upper()) or {}
        if len(s) < minimo:
            return False
        from ..agentes.mae import series_a_velas
        return self.agregar(ticker, series_a_velas(s)[:-1] if max(s) == ahora().date().isoformat() else series_a_velas(s), fuente="mae") > 0

    def asegurar(self, ticker: str, max_consultas_restantes: int = 1, titulo: dict | None = None) -> list[dict]:
        """Si el ticker no tiene historial, lo carga una sola vez (acciones/bonos: IOL, 1 consulta; CEDEARs: gratis)."""
        velas = self.velas(ticker)
        if not velas and titulo and titulo.get("grupo") == "cedears":
            return self.asegurar_cedear(ticker, titulo.get("ultimo"))
        if not velas and titulo and titulo.get("grupo") in ("soberanos", "ons", "letras", "bonos"):
            if self.asegurar_mae(ticker):  # bonos y ONs: primero nuestro histórico de MAE (gratis)
                return self.velas(ticker)
        if velas or self.iol is None or max_consultas_restantes <= 0:
            return velas
        if not self.iol.consumo.puede_consultar(1):
            return velas
        hasta = ahora().date() - timedelta(days=1)
        desde = hasta - timedelta(days=int(config()["iol"]["historial_dias_inicial"]))
        try:
            nuevas = self.iol.historial(ticker, desde, hasta)
        except Exception:
            return velas
        self.agregar(ticker, nuevas, fuente="iol")
        return self.velas(ticker)

    def agregar(self, ticker: str, nuevas: list[dict], fuente: str = "panel") -> int:
        """Agrega velas sin duplicar fechas. Devuelve cuántas agregó."""
        t = ticker.upper()
        velas = self.velas(t)
        existentes = {v["fecha"] for v in velas}
        agregadas = 0
        for v in nuevas:
            if not v.get("fecha") or v["fecha"] in existentes or not v.get("cierre"):
                continue
            velas.append({**v, "fuente": fuente})
            existentes.add(v["fecha"])
            agregadas += 1
        if agregadas:
            velas.sort(key=lambda v: v["fecha"])
            ajustar_splits(velas)
            self._mem[t] = velas
            self._sucio.add(t)
            self.indice[t] = {"desde": velas[0]["fecha"], "hasta": velas[-1]["fecha"], "ruedas": len(velas)}
        return agregadas

    def corregir(self, ticker: str, vela: dict, fuente: str = "reparacion") -> bool:
        """26/12: pisa UNA rueda ya guardada con el dato bueno (agregar() nunca pisa). Solo para reparaciones revisadas."""
        t = ticker.upper()
        velas = self.velas(t)
        for i, v in enumerate(velas):
            if v["fecha"] == vela["fecha"]:
                velas[i] = {**vela, "fuente": fuente}
                self._sucio.add(t)
                return True
        return False

    def vela_del_dia(self, titulo: dict, fecha: date | None = None) -> dict | None:
        """Arma la vela de hoy con el último panel (gratis)."""
        if not titulo.get("ultimo"):
            return None
        f = (fecha or ahora().date()).isoformat()
        # 19/11: si el panel viene viejo (sin volumen y con la misma apertura/máximo/mínimo que la última vela), no se arma
        # la vela: el 17/11 quedaron 100+ papeles con la vela del día anterior copiada (VXX entre ellos)
        # 26/12: el control de abajo no alcanzaba: del 24/11 al 01/12 el panel vino atrasado y el cierre o el mínimo diferían
        # apenas de la última vela (foto de las 17:10 contra el dato final), y quedaron ~700 ruedas con precios del día anterior.
        # Una acción, un CEDEAR o un soberano (panel de IOL) sin volumen no operó hoy (o el panel es viejo): no hay vela. La completa después completar_ruedas.
        if titulo.get("grupo") in ("acciones", "cedears", "soberanos") and not titulo.get("volumen"):
            return None
        prev = (self.velas(titulo.get("simbolo") or "") or [None])[-1] if titulo.get("simbolo") else None
        if prev and prev.get("fecha") != f and not titulo.get("volumen") and (
                (titulo.get("apertura"), titulo.get("maximo"), titulo.get("minimo")) == (prev.get("apertura"), prev.get("maximo"), prev.get("minimo"))
                or titulo["ultimo"] == prev.get("cierre")):
            return None
        return {"fecha": f, "apertura": titulo.get("apertura") or titulo["ultimo"],
                "maximo": titulo.get("maximo") or titulo["ultimo"], "minimo": titulo.get("minimo") or titulo["ultimo"],
                "cierre": titulo["ultimo"], "volumen": titulo.get("volumen") or 0}

    def guardar(self) -> None:
        lotes = set()
        for t in self._sucio:
            self._lote(t)[t] = self._mem[t]
            lotes.add(self.lote_de(t))
        for k in sorted(lotes):
            self.almacen.put(k, self._lotes[k])
        if self._sucio:
            self.almacen.put("cache/indice", self.indice)
        self._sucio.clear()
        self._guardar_sin_historial()
