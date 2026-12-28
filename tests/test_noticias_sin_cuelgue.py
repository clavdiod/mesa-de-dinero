"""28/12/2026: leer noticias no puede frenar la ronda (la de las 12:30 se cortó a los 12 minutos)."""
from types import SimpleNamespace as NS

from mesa.datos import gratis

RSS = b'<rss version="2.0"><channel><title>x</title><item><title>%s</title></item></channel></rss>'


def _con_reloj(monkeypatch, tarda):
    t, pedidos = [0.0], []

    def get(url, **_):
        pedidos.append(url); t[0] += tarda(url)
        if "falla" in url:
            raise OSError("cortado")
        return NS(content=RSS % url.encode())
    monkeypatch.setattr(gratis, "time", NS(monotonic=lambda: t[0]))
    monkeypatch.setattr(gratis._SN, "get", get)
    return t, pedidos


def test_un_sitio_lento_se_saltea_y_los_demas_se_leen(monkeypatch, capsys):
    t, ped = _con_reloj(monkeypatch, lambda u: 18 if "lento" in u else .3)
    xs = gratis.noticias([f"https://lento.com/{i}" for i in range(28)] + [f"https://ok.com/{i}" for i in range(13)], max_items=2000)
    assert t[0] < 80 and sum("ok.com" in u for u in ped) == 13 and len(xs) == len(ped)
    assert "24 de 41 fuentes sin leer" in capsys.readouterr().out


def test_tope_total_aunque_fallen_todos(monkeypatch):
    t, ped = _con_reloj(monkeypatch, lambda u: 20)
    assert gratis.noticias([f"https://falla{i}.com/x" for i in range(41)]) == [] and t[0] <= gratis.TOPE_NOTICIAS + 20


def test_normal_lee_todo_y_no_avisa(monkeypatch, capsys):
    _, ped = _con_reloj(monkeypatch, lambda u: .5)
    assert len(gratis.noticias([f"https://s.com/{i}" for i in range(41)], max_items=2000)) == 41 and not capsys.readouterr().out
