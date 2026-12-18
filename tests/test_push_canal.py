"""30/11: llega un solo aviso (app de la mesa; ntfy si no hay acuse). Con canal ntfy, todo sale por ntfy (lo sin novedad con prioridad baja) y no se usa la app de la mesa."""
from mesa.nucleo import push


class Alm(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def put(self, k, v):
        self[k] = v


def _espiar(monkeypatch, ok=True):
    enviados, web = [], []
    monkeypatch.setattr(push, "_respaldo", lambda a, t, x, p=4: enviados.append((t, p)) or ok)
    monkeypatch.setattr(push, "enviar", lambda subs, datos=None: web.append(len(subs)) or {"enviadas": len(subs), "vencidas": []})
    return enviados, web


def test_canal_ntfy_manda_todo_por_ntfy(monkeypatch):
    enviados, web = _espiar(monkeypatch)
    a = Alm({"usuario/avisos": {"canal": "ntfy"}, "push/suscripciones": [{"endpoint": "https://x"}]})
    push.avisar(a, "Ronda 12:00: sin cambios", "nada nuevo", False)
    push.avisar(a, "🗳️ Comité: comprar X", "objetivo", True)
    assert enviados == [("Ronda 12:00: sin cambios", 2), ("🗳️ Comité: comprar X", 4)] and web == []


def test_canal_ntfy_si_falla_usa_la_app(monkeypatch):
    enviados, web = _espiar(monkeypatch, ok=False)
    a = Alm({"usuario/avisos": {"canal": "ntfy"}, "push/suscripciones": [{"endpoint": "https://x"}]})
    push.avisar(a, "Alerta", "texto", True)
    assert web == [1]


def _sin_espera(monkeypatch):
    monkeypatch.setattr(push, "ESPERA_ACUSE", 0)
    monkeypatch.setattr(push.time, "sleep", lambda s: None)


def test_por_defecto_llega_una_sola(monkeypatch):
    """30/11: si el celular acusa recibo del push de la app, no se manda también por ntfy."""
    enviados, web = _espiar(monkeypatch)
    _sin_espera(monkeypatch)
    a = Alm({"push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 10**14}})
    r = push.avisar(a, "Ronda", "sin cambios", False)
    assert enviados == [] and web == [1] and r["acuse"] is True


def test_ambos_ya_no_duplica(monkeypatch):
    enviados, web = _espiar(monkeypatch)
    _sin_espera(monkeypatch)
    a = Alm({"usuario/avisos": {"canal": "ambos"}, "push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 10**14}})
    push.avisar(a, "Alerta", "texto", True)
    assert enviados == [] and web == [1]


def test_sin_acuse_queda_pendiente_para_el_worker(monkeypatch):
    """Google aceptó el push pero el celular no lo pidió todavía: no se manda ntfy ya (puede llegar tarde, 30/11 15:50);
    queda en push/pendiente y el Worker lo manda por ntfy si a los 6 minutos sigue sin acuse."""
    enviados, web = _espiar(monkeypatch)
    _sin_espera(monkeypatch)
    monkeypatch.setattr(push, "_tema", lambda a: "tema-x")
    a = Alm({"push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 1}})  # acuse viejo
    r = push.avisar(a, "Ronda", "sin cambios", False)
    assert enviados == [] and r["acuse"] is False
    pd = a["push/pendiente"]
    assert pd["titulo"] == "Ronda" and pd["prioridad"] == 2 and pd["tema"] == "tema-x"


def test_pendiente_anterior_sin_acuse_sale_por_ntfy(monkeypatch):
    enviados, web = _espiar(monkeypatch)
    _sin_espera(monkeypatch)
    monkeypatch.setattr(push, "_tema", lambda a: "tema-x")
    a = Alm({"push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 1},
             "push/pendiente": {"t": 1000000, "titulo": "Ronda 15:50", "texto": "vieja", "prioridad": 4}})
    push.avisar(a, "Ronda 15:55", "nueva", False)
    assert enviados == [("Ronda 15:50", 4)] and a["push/pendiente"]["titulo"] == "Ronda 15:55"


def test_push_vencido_va_por_ntfy_aunque_no_sea_importante(monkeypatch):
    enviados = []
    monkeypatch.setattr(push, "_respaldo", lambda a, t, x, p=4: enviados.append((t, p)) or True)
    monkeypatch.setattr(push, "enviar", lambda subs, datos=None: {"enviadas": 0, "vencidas": ["https://x"]})
    a = Alm({"push/suscripciones": [{"endpoint": "https://x"}]})
    push.avisar(a, "Ronda", "sin cambios", False)
    assert ("Ronda", 2) in enviados and a["push/suscripciones"] == []


def test_lee_el_acuse_sin_cache(monkeypatch):
    _sin_espera(monkeypatch)
    a = Alm({"push/acuse": {"t": 10**14}})
    a._cache = {"push/acuse": {"t": 1}}
    assert push._esperar_acuse(a, 1000)


def test_canal_app_sigue_como_antes(monkeypatch):
    enviados, web = _espiar(monkeypatch)
    _sin_espera(monkeypatch)
    a = Alm({"usuario/avisos": {"canal": "app"}, "push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 10**14}})
    push.avisar(a, "Ronda", "sin cambios", False)
    assert enviados == [] and web == [1]


def test_ntfy_abre_la_app_al_tocarlo(monkeypatch):
    """01/12: tocar el aviso de ntfy abre la app de la mesa, que al abrirse renueva sola la suscripción vencida."""
    enviados = []
    monkeypatch.setenv("MESA_WORKER_URL", "mesa.ejemplo.dev/")
    monkeypatch.setattr(push, "_tema", lambda a: "tema-x")

    class R:
        status_code, ok = 200, True
    monkeypatch.setattr(push.requests, "post", lambda url, timeout, json: enviados.append(json) or R())
    assert push._respaldo(None, "Ronda", "texto")
    assert enviados[0]["click"] == "https://mesa.ejemplo.dev"


def test_con_avisos_cortados_el_ntfy_dice_como_reactivarlos(monkeypatch):
    enviados = []
    monkeypatch.setattr(push, "_respaldo", lambda a, t, x, p=4: enviados.append((t, x)) or True)
    monkeypatch.setattr(push, "enviar", lambda subs, datos=None: {"enviadas": 0, "vencidas": []})
    a = Alm({"push/suscripciones": [], "push/corte": {"desde": "2026-12-01 13:32", "avisado": True}})
    push.avisar(a, "Ronda 14:00", "sin cambios", False)
    assert enviados[-1][0] == "Ronda 14:00" and "tocá acá" in enviados[-1][1]


def test_aviso_importante_perdido_se_reenvia_al_volver(monkeypatch):
    """18/12 (MOLI): el ENTRAR salió solo por ntfy porque la app estaba cortada; al volver la app, se repite."""
    enviados, datos = [], []
    monkeypatch.setattr(push, "_respaldo", lambda a, t, x, p=4: enviados.append(t) or True)
    _sin_espera(monkeypatch)
    estado = {"ok": False}

    def enviar(subs, d=None):
        datos.append(d)
        return {"enviadas": len(subs) if estado["ok"] else 0, "vencidas": []}
    monkeypatch.setattr(push, "enviar", enviar)
    a = Alm({"push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 10**14}})
    push.avisar(a, "⭐ Ronda 13:10: la mesa dice ENTRAR en MOLI", "Comprá 10 MOLI", True)
    push.avisar(a, "Ronda 13:20: sin cambios", "nada", False)
    assert len(a["push/perdidos"]) == 1
    estado["ok"] = True
    push.avisar(a, "Ronda 13:30: sin cambios", "nada", False)
    perdidos = [d for d in datos if d and d.get("tag") == "mesa-perdidos"]
    assert len(perdidos) == 1 and "MOLI" in perdidos[0]["cuerpo"] and a["push/perdidos"] == []
    push.avisar(a, "Ronda 13:40: sin cambios", "nada", False)
    assert len([d for d in datos if d and d.get("tag") == "mesa-perdidos"]) == 1
