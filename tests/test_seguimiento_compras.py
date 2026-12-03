"""03/12 (Clau, CADO): las compras grandes revisadas se siguen solas y se mide si la mesa acertó."""
from datetime import date, timedelta

from mesa.agentes import seguimiento_compras as sc


class Alm(dict):
    def put(self, k, v):
        self[k] = v


def _dias(n, desde=date(2026, 12, 4)):
    d, out = desde, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def test_semilla_cado_y_no_duplica():
    lista = sc.cargar(Alm())
    assert lista[0]["ticker"] == "CADO" and lista[0]["precio_ref"] == 529 and not lista[0]["entrar"]
    rev = [{"ticker": "CADO: compra grande → no entrar", "entrar": False, "precio_ref": 529, "motivos": ["spread"]}]
    assert not sc.anotar(lista, rev, date(2026, 12, 3), "15:30")  # mismo papel y día: ya estaba
    assert sc.anotar(lista, [{"ticker": "⭐ TRAN: la mesa dice ENTRAR", "entrar": True, "precio_ref": 1000}], date(2026, 12, 3), "15:30")
    assert lista[-1]["ticker"] == "TRAN" and lista[-1]["entrar"]


def test_no_entrar_acierta_si_baja_y_falla_si_sube_mas_que_la_comision():
    lista = sc.cargar(Alm())
    nov = []
    for i, d in enumerate(_dias(20)):
        nov += sc.actualizar(lista, {"CADO": {"ultimo": 520 if i < 10 else 560}}, d)
    x = lista[0]
    assert x["resultados"]["5"]["acerto"] is True       # 520 contra 529: no convenía entrar
    assert x["resultados"]["20"]["acerto"] is False     # 560 (+5,9%): la mesa se equivocó
    assert len(nov) == 2 and "a la semana" in nov[0] and "al mes" in nov[1]
    # cerrado al mes: no se sigue más
    assert sc.actualizar(lista, {"CADO": {"ultimo": 600}}, date(2027, 2, 1)) == []
    b = sc.balance(lista, "20")["no_entrar"]
    assert b["casos"] == 1 and b["aciertos"] == 0


def test_frase_aviso_y_alarma_del_informe():
    lista = [{"id": f"X{i}", "ticker": f"X{i}", "fecha": "2026-11-01", "entrar": False, "precio_ref": 100,
              "resultados": {"20": {"dif_pct": 5, "neto_pct": 3.8, "acerto": i < 3}}} for i in range(10)]
    assert "acertó 3" in sc.frase_aviso(lista, False)
    assert sc.frase_aviso(lista, True) == ""
    lin = sc.lineas_informe(lista)
    assert any("frenando oportunidades buenas" in l for l in lin)
