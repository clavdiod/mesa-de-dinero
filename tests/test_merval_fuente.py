from mesa.agentes import anticipadores as A


class _Alm:
    def __init__(self, d):
        self.d = d

    def get(self, k):
        return self.d.get(k)


def test_merval_de_byma_si_yahoo_no_da(monkeypatch):
    from mesa.datos import gratis
    monkeypatch.setattr(gratis, "yahoo", lambda s, r="2y": [["2020-01-02", 40000.0], ["2026-10-16", 2848945.25]])
    fs = [f"2026-11-{d:02d}" for d in range(1, 26)]
    alm = _Alm({"bymaeduca/merval": {"f": fs, "ars": [2_900_000 + i for i in range(25)]}})
    m = A.merval_pesos("6mo", alm)
    assert m["2020-01-02"] == 40000.0  # lo anterior a BYMA sigue saliendo de Yahoo
    assert "2026-10-16" in m and m["2026-11-25"] == 2_900_024
    assert len(m) == 27


def test_sin_byma_queda_yahoo(monkeypatch):
    from mesa.datos import gratis
    monkeypatch.setattr(gratis, "yahoo", lambda s, r="2y": [["2026-10-16", 1.0]])
    assert A.merval_pesos("6mo", _Alm({})) == {"2026-10-16": 1.0}
