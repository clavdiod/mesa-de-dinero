"""22/12/2026: examen con datos que la prueba anterior NO usó. Criterio fijado ANTES de correrlo:
divergencia alcista, 5 ruedas a cada lado, a 20 ruedas, exceso contra el promedio del mismo día. APRUEBA si el margen queda entero
arriba de cero en A y en B (C es de apoyo: son pocos papeles).
A) los mismos CEDEARs, en los años anteriores a la prueba (2000 a 2016);
B) los CEDEARs del panel que NO estaban en la prueba, 2000 a hoy;
C) ADRs argentinos en dólares, antes de 2017.
Solo lectura; no imprime papeles."""
import numpy as np
import probar_divergencia as P


def examen(nombre, series, hasta=None):
    casos, prom = P.medir(series)
    for k in P.HS:
        for nom in ("alcista", "min_sin_div"):
            x = [y for y in casos.get((nom, k)) or [] if not hasta or y[0] < hasta]
            if len(x) < 30:
                print(f"::notice::{nombre} {k}r {nom}: {len(x)} casos, no alcanza"); continue
            r, e = np.array([y[1] for y in x]) * 100, np.array([y[2] for y in x]) * 100
            lo, hi = P.margen([y[0] for y in x], e); an = {}
            for y, z in zip(x, e): an.setdefault(y[0][:4], []).append(z)
            an = [np.mean(v) for v in an.values() if len(v) >= 5]
            print(f"::notice::{nombre} {k}r {nom}: {len(x)} casos {min(y[0] for y in x)[:4]}-{max(y[0] for y in x)[:4]} · neto {r.mean():+.2f}% · suben {np.mean(r > 0) * 100:.0f}% · "
                  f"EXCESO {e.mean():+.2f}% [{lo:+.2f}, {hi:+.2f}] mediana {np.median(e):+.2f}% · años a favor {sum(1 for z in an if z > 0)}/{len(an)}")


def main():
    from concurrent.futures import ThreadPoolExecutor
    from mesa.agentes.adr import ADRS
    from mesa.cierre import _universo_cedears
    from mesa.datos import gratis
    from mesa.nucleo.almacen import almacen_por_defecto
    a = almacen_por_defecto()
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    ced = {t for t, x in panel.items() if x and x[4] == "cedears"}
    usados = _universo_cedears(a)
    otros = sorted(t for t in ced if t not in usados and not (t[-1:] in ("D", "C") and t[:-1] in ced))

    def bajar(tks):
        with ThreadPoolExecutor(6) as ex:
            crudo = list(ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "max"), tks))
        return {t: w for t, v in zip(tks, crudo) if len(w := P.limpiar(v)) >= 400}
    adrs = sorted(set(ADRS.values()))
    A = {t: [x for x in v if x[0] < "2017-03-01"] for t, v in bajar(usados).items()}
    A = {t: v for t, v in A.items() if len(v) >= 400}
    B = {t: v for t, v in bajar([t for t in otros if t not in adrs]).items()}
    C = {t: [x for x in v if x[0] < "2017-03-01"] for t, v in bajar(adrs).items()}
    C = {t: v for t, v in C.items() if len(v) >= 400}
    print(f"::notice::A {len(A)} papeles, B {len(B)} (de {len(otros)}), C {len(C)}")
    examen("A mismos, antes", A); examen("B otros CEDEARs", B); examen("B otros, solo desde 2017", {t: [x for x in v if x[0] >= "2016-12-01"] for t, v in B.items() if sum(x[0] >= "2016-12-01" for x in v) >= 400})
    examen("C ADRs argentinos, antes", C)


if __name__ == "__main__":
    main()
