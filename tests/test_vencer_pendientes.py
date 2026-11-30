from datetime import date

from mesa.nucleo.registro import Registro


class Alm(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def put(self, k, v):
        self[k] = v


def _p(pid, fecha, decision="pendiente"):
    return {"id": pid, "fecha": fecha, "decision": decision, "seguimiento": {"estado": "pendiente"}}


def test_vencen_las_de_dias_anteriores_y_quedan_las_de_hoy():
    a = Alm({"registro/propuestas": [_p("hoy", "2026-11-30"), _p("ayer", "2026-11-27"),
                                     _p("aprob", "2026-11-27", "aprobada")],
             "usuario/decisiones": {"rech": {"decision": "rechazada"}}})
    a["registro/propuestas"].append(_p("rech", "2026-11-26"))
    r = Registro(a)
    assert r.vencer_pendientes(date(2026, 11, 30)) == 1
    d = {p["id"]: p["decision"] for p in r.propuestas}
    assert d == {"hoy": "pendiente", "ayer": "vencida", "aprob": "aprobada", "rech": "rechazada"}
    # el seguimiento en prueba no se toca
    assert all(p["seguimiento"]["estado"] == "pendiente" for p in r.propuestas)
