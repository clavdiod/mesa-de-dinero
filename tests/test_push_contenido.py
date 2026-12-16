"""16/12: la compra de CLS (15:50) llegó al celular pero se mostró el "sin cambios" de la ronda anterior: el celular pedía
el texto al Worker y Cloudflare KV todavía tenía la ronda vieja. Ahora el texto viaja cifrado dentro del push."""
import json
import struct

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from mesa import ronda
from mesa.nucleo import push


def _descifrar(cuerpo: bytes, ua_k, auth: bytes) -> bytes:
    """Lo que hace el navegador (RFC 8291), para probar que el cifrado es el correcto."""
    sal, rs, idlen = cuerpo[:16], *struct.unpack("!IB", cuerpo[16:21])
    as_pub = cuerpo[21:21 + idlen]
    ua_pub = ua_k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    secreto = ua_k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
    ikm = push._hkdf(auth, secreto, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    cek = push._hkdf(sal, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = push._hkdf(sal, ikm, b"Content-Encoding: nonce\x00", 12)
    claro = AESGCM(cek).decrypt(nonce, cuerpo[21 + idlen:], None)
    assert rs == 4096 and claro.endswith(b"\x02")
    return claro[:-1]


def test_cifrado_se_descifra_como_en_el_navegador():
    ua_k = ec.generate_private_key(ec.SECP256R1())
    ua_pub = ua_k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = b"0123456789abcdef"
    sub = {"endpoint": "https://fcm.googleapis.com/x", "keys": {"p256dh": push._b64u(ua_pub), "auth": push._b64u(auth)}}
    datos = {"titulo": "📅 Posición de 12 meses: comprar CLS a 20.070", "cuerpo": "ñandú"}
    claro = _descifrar(push.cifrar(sub, json.dumps(datos, ensure_ascii=False).encode()), ua_k, auth)
    assert json.loads(claro) == datos


def test_sin_claves_va_sin_contenido():
    assert push.cifrar({"endpoint": "https://x"}, b"{}") is None


def test_avisar_manda_el_texto_en_el_push(monkeypatch):
    vistos = []
    monkeypatch.setattr(push, "enviar", lambda subs, datos=None: vistos.append(datos) or {"enviadas": 1, "vencidas": []})
    monkeypatch.setattr(push, "ESPERA_ACUSE", 0)

    class Alm(dict):
        def put(self, k, v):
            self[k] = v
    push.avisar(Alm({"push/suscripciones": [{"endpoint": "https://x"}], "push/acuse": {"t": 10**14}}),
                "Ronda 15:45: sin cambios", "nada", False, silencioso=True)
    assert vistos == [{"titulo": "Ronda 15:45: sin cambios", "cuerpo": "nada", "importante": False, "silencioso": True, "tag": "mesa-ronda"}]


def test_compra_cls_tiene_su_propio_aviso_aunque_haya_parte_sin_cambios():
    cls = {"ticker": "CLS", "linea": "posicion", "meses": 12, "cantidad_sugerida": 1, "monto_sugerido": 20070,
           "plan": {"entrada": 20070.0, "stop": 15052.5}}
    parte = {"push": True, "nivel": "sin_cambios", "titulo": "Ronda 15:50: sin cambios", "texto": "..."}
    av = ronda.contenido_aviso([cls], parte, [], "2026-12-16", "15:50")
    assert av == {"importante": True, "titulo": "📅 Posición de 12 meses: comprar CLS a 20.070",
                  "cuerpo": "1 unidades (~$20.070) · alarma 15.052,5. Entrá para ver por qué y decidir."}
    assert "tag" not in av and not av.get("silencioso")


def test_parte_sin_cambios_no_suena():
    parte = {"push": True, "nivel": "sin_cambios", "titulo": "Ronda 16:55: sin cambios", "texto": "no invertir"}
    av = ronda.contenido_aviso([], parte, [], "2026-12-16", "16:55")
    assert av["silencioso"] and av["tag"] == "mesa-ronda" and not av["importante"]


def test_comite_con_baja():
    p = {"ticker": "ALUA", "precio_al_proponer": 960, "plan": {"entrada": 930, "objetivo": 1100, "stop": 850}, "ruedas": 20}
    av = ronda.contenido_aviso([p, {}], None, [], "2026-12-16", "12:00")
    assert av["titulo"] == "🗳️ Comité: comprar ALUA solo si baja a 930 (hoy 960)"
    assert av["cuerpo"] == "Objetivo 1.100 · stop 850 · plazo 20 ruedas. (+1 más) Entrá para ver los votos y decidir."
