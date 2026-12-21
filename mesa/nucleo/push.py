"""Avisos push al celular sin librerías extra.

Se usa Web Push "sin contenido": la notificación solo despierta a la web instalada, que pide las
propuestas nuevas al Worker y las muestra. Así no hace falta cifrar el mensaje; alcanza con firmar
un token VAPID (ES256) con la clave privada guardada en los secretos (VAPID_PRIVADA, en base64url).

16/12: el aviso ahora lleva el texto adentro (cifrado, RFC 8291). La compra de CLS de las 15:50 llegó al celular, pero
el celular le pide el texto al Worker y Cloudflare KV puede mostrar la ronda anterior hasta ~60 s (tarda en copiarse
entre ciudades): así se puede mostrar el "sin cambios" anterior, sin sonar, y la compra queda solo en la app.
Con el texto dentro del push se muestra exactamente lo que mandó la ronda. Sin claves (suscripción vieja) sigue
el modo "sin contenido".
"""
from __future__ import annotations

import base64
import json
import os
import struct
import time
from urllib.parse import urlparse

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .config import env


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def generar_claves() -> dict:
    k = ec.generate_private_key(ec.SECP256R1())
    priv = k.private_numbers().private_value.to_bytes(32, "big")
    pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {"privada": _b64u(priv), "publica": _b64u(pub)}


def _jwt(aud: str, privada_b64u: str, sub: str) -> str:
    k = ec.derive_private_key(int.from_bytes(_b64u_dec(privada_b64u), "big"), ec.SECP256R1())
    head = _b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
    body = _b64u(json.dumps({"aud": aud, "exp": int(time.time()) + 12 * 3600, "sub": sub}).encode())
    der = k.sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return f"{head}.{body}.{_b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def _hkdf(sal: bytes, ikm: bytes, info: bytes, largo: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=largo, salt=sal, info=info).derive(ikm)


def cifrar(sub: dict, datos: bytes) -> bytes | None:
    """Cuerpo cifrado aes128gcm (RFC 8291/8188) para una suscripción con claves p256dh y auth; None si no las tiene."""
    keys = sub.get("keys") or {}
    if not (keys.get("p256dh") and keys.get("auth")):
        return None
    ua_pub = _b64u_dec(keys["p256dh"])
    auth = _b64u_dec(keys["auth"])
    as_k = ec.generate_private_key(ec.SECP256R1())
    as_pub = as_k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    secreto = as_k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub))
    ikm = _hkdf(auth, secreto, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    sal = os.urandom(16)
    cek = _hkdf(sal, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(sal, ikm, b"Content-Encoding: nonce\x00", 12)
    cifrado = AESGCM(cek).encrypt(nonce, datos + b"\x02", None)
    return sal + struct.pack("!IB", 4096, len(as_pub)) + as_pub + cifrado


def enviar(suscripciones: list[dict], datos: dict | None = None) -> dict:
    priv, pub = env("VAPID_PRIVADA"), env("VAPID_PUBLICA")
    if not (priv and pub) or not suscripciones:
        return {"enviadas": 0, "vencidas": []}
    sub = env("VAPID_CONTACTO", "mailto:mesa@example.com")
    ok, vencidas, codigos = 0, [], []
    for s in suscripciones:
        ep = s.get("endpoint")
        if not ep:
            continue
        u = urlparse(ep)
        try:
            cuerpo = None
            if datos:
                try:
                    cuerpo = cifrar(s, json.dumps(datos, ensure_ascii=False).encode())
                except Exception as ex:
                    print(f"[push] no se pudo cifrar el texto (va sin contenido): {ex}")
            h = {"TTL": "3600", "Urgency": "high",
                 "Authorization": f"vapid t={_jwt(f'{u.scheme}://{u.netloc}', priv, sub)}, k={pub}"}
            if cuerpo:
                h.update({"Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream"})
            else:
                h["Content-Length"] = "0"
            r = requests.post(ep, timeout=15, headers=h, data=cuerpo)
            codigos.append(f"{u.netloc}:{r.status_code}")
            if r.status_code in (404, 410):
                vencidas.append(ep)
            elif r.ok:
                ok += 1
        except Exception as ex:
            codigos.append(f"{u.netloc}:error {type(ex).__name__}")
            continue
    return {"enviadas": ok, "vencidas": vencidas, "codigos": codigos}


# ---------- 19/11: que avise SIEMPRE ----------
# A las 12:10 del 19/11 Google (FCM) contestó 410: la suscripción del celular había vencido y se borró. La propuesta de
# VXX de las 12:40 no llegó. Ahora:
# 1) la suscripción vencida se anota (push/vencidas) y queda marcado el corte (push/corte), así la app, al abrirse,
#    sabe que tiene que pedir una suscripción NUEVA (no reusar la vieja) y la reemplaza sola;
# 2) si el aviso importante no llegó a ningún celular, va por el canal de respaldo (ntfy, gratis), si está configurado;
# 3) apenas se detecta el corte, también se avisa por el respaldo que hay que abrir la app.
def _tema(almacen):
    return env("NTFY_TEMA") or ((almacen.get("usuario/ntfy") or {}).get("tema") if almacen is not None else None)


def _url_app():
    """01/12: al tocar un aviso de ntfy se abre la app de la mesa; al abrirse, la app renueva sola la suscripción de avisos."""
    u = (env("MESA_WORKER_URL") or "").strip().rstrip("/")
    if u and not u.startswith(("http://", "https://")):
        u = "https://" + u
    return u or None


def _respaldo(almacen, titulo: str, texto: str, prioridad: int = 4) -> bool:
    tema = _tema(almacen)
    if not tema:
        return False
    cuerpo = {"topic": tema, "title": titulo[:120], "message": texto[:900], "priority": prioridad, "tags": ["chart_with_upwards_trend"]}
    if _url_app():
        cuerpo["click"] = _url_app()
    try:
        r = requests.post("https://ntfy.sh", timeout=15, json=cuerpo)
        print(f"[push] respaldo ntfy: {r.status_code}")
        return r.ok
    except Exception as ex:
        print(f"[push] respaldo ntfy error: {ex}")
        return False


# 30/11: Clau recibía cada aviso dos veces (app de la mesa + ntfy). Ahora llega UNO: va por la app de la mesa y ntfy
# queda de respaldo. Que Google acepte el push (201) no prueba que llegó, así que el Worker anota un acuse
# (push/acuse) cuando el celular pide el texto del aviso (/api/aviso, lo hace el service worker al recibirlo).
# Si el push no salió (suscripción vencida, error) o no hay acuse en ~2 minutos, se manda por ntfy.
# 30/11 15:50: el celular (en reposo) tardó ~3 minutos en recibir el push y llegó también el de ntfy. Ahora la ronda espera
# 90 s; si no hay acuse, deja el aviso en push/pendiente y el reloj del Worker (cada 5 min) lo manda por ntfy solo si a
# los 6 minutos el celular sigue sin acusar recibo (si el acuse llega antes, el Worker borra el pendiente).
ESPERA_ACUSE = 90    # segundos (la lectura de Cloudflare KV puede tardar hasta ~60 s en ver el acuse)
PASO_ACUSE = 10


def _leer_fresco(almacen, clave):
    cache = getattr(almacen, "_cache", None)
    if isinstance(cache, dict):
        cache.pop(clave, None)
    return almacen.get(clave)


def _esperar_acuse(almacen, desde_ms: int) -> bool:
    fin = time.time() + ESPERA_ACUSE
    while True:
        try:
            ac = _leer_fresco(almacen, "push/acuse") or {}
            if (ac.get("t") or 0) >= desde_ms - 5000:
                return True
        except Exception as ex:
            print(f"[push] no se pudo leer el acuse: {ex}")
        if time.time() >= fin:
            return False
        time.sleep(PASO_ACUSE)


# 18/12 (Clau, MOLI): el 16/12 a las 13:10 la mesa dijo ENTRAR en MOLI, pero Google había dado de baja la suscripción
# (410 a las 13:01) y el aviso salió solo por ntfy. A las 13:32 la app volvía a recibir avisos y nadie lo repitió.
# Ahora cada aviso importante que no llega a la app queda en push/perdidos y, apenas la app vuelve a recibir, se
# manda UNO con todo lo que se perdió ese día (lo de días anteriores ya no sirve: los precios cambiaron).
MAX_PERDIDOS = 6


def _guardar_perdido(almacen, t, titulo: str, cuerpo: str):
    hoy = t.date().isoformat()
    lista = [x for x in (almacen.get("push/perdidos") or []) if x.get("fecha") == hoy]
    lista.append({"fecha": hoy, "hora": t.strftime("%H:%M"), "titulo": titulo[:160], "texto": cuerpo[:600]})
    almacen.put("push/perdidos", lista[-MAX_PERDIDOS:])


def texto_perdidos(lista: list) -> tuple[str, str]:
    n = len(lista)
    titulo = f"📬 Te perdiste {n} aviso{'s' if n > 1 else ''} mientras los avisos estaban cortados"
    cuerpo = "\n\n".join(f"{x.get('hora')} · {x.get('titulo')}\n{x.get('texto')}" for x in lista)
    return titulo, cuerpo


def _reenviar_perdidos(almacen, subs, t):
    lista = almacen.get("push/perdidos") or []
    if not lista:
        return
    almacen.put("push/perdidos", [])
    lista = [x for x in lista if x.get("fecha") == t.date().isoformat()]
    if not lista:
        return
    titulo, cuerpo = texto_perdidos(lista)
    r = enviar(subs, {"titulo": titulo[:200], "cuerpo": cuerpo[:1500], "importante": True, "silencioso": False, "tag": "mesa-perdidos"})
    print(f"[push] reenviados {len(lista)} avisos perdidos durante el corte: {r.get('codigos')}")
    if not r.get("enviadas"):
        almacen.put("push/perdidos", lista)


def avisar(almacen, titulo: str | None = None, texto: str | None = None, importante: bool = False,
           silencioso: bool = False, tag: str | None = None) -> dict:
    """Manda UN aviso: por la app de la mesa y, solo si no llega, por ntfy (o al revés con canal "ntfy")."""
    from ..nucleo.reloj import ahora
    # usuario/avisos.canal: "app" (por defecto: app de la mesa, ntfy de respaldo) o "ntfy" (todo por ntfy; la app solo si
    # ntfy falla). "ambos" (27/11) se dejó de usar el 30/11 porque llegaban dos notificaciones iguales: se trata como "app".
    canal = ((almacen.get("usuario/avisos") or {}).get("canal") or "app") if almacen is not None else "app"
    cuerpo = texto or "Entrá a la mesa para ver el detalle."
    prio = 4 if importante else 2  # lo sin novedad va a ntfy con prioridad baja (no suena)
    if canal == "ntfy" and titulo and _respaldo(almacen, titulo, cuerpo, prio):
        return {"enviadas": 0, "vencidas": [], "ntfy": True}
    por_ntfy = canal == "ntfy"  # si ntfy ya falló, no se reintenta
    subs = almacen.get("push/suscripciones") or []
    desde_ms = int(time.time() * 1000)
    # 16/12: el texto viaja dentro del push (lo que se muestra es lo de ESTA ronda, no lo que KV tenga a mano)
    datos = ({"titulo": titulo[:200], "cuerpo": cuerpo[:1500], "importante": bool(importante), "silencioso": bool(silencioso),
              "tag": tag or ("mesa-ronda" if silencioso else "mesa")} if titulo else None)
    res = enviar(subs, datos)
    # 21/12: el tipo de aviso (sin el título: el registro es público) para saber si sonó o fue silencioso
    tipo = "sin texto" if not datos else ("silencioso" if silencioso else ("importante" if importante else "normal"))
    print(f"[push] {len(subs)} suscripciones, enviadas {res['enviadas']} ({tipo}): {res.get('codigos')}")
    t = ahora()
    if res["enviadas"] and datos and not silencioso:
        almacen.put("push/ultimo_sonoro", time.time())  # 21/12: para el parte con sonido cada hora (ronda.con_sonido_cada_hora)
    if res["vencidas"]:
        almacen.put("push/suscripciones", [s for s in subs if s.get("endpoint") not in res["vencidas"]])
        venc = (almacen.get("push/vencidas") or []) + [{"endpoint": e, "fecha": t.date().isoformat(), "hora": t.strftime("%H:%M")} for e in res["vencidas"]]
        almacen.put("push/vencidas", venc[-20:])
    if res["enviadas"] == 0:
        corte = almacen.get("push/corte") or {}
        nuevo = not corte.get("desde")
        if nuevo:
            corte = {"desde": f"{t.date().isoformat()} {t.strftime('%H:%M')}", "avisado": False}
        if not corte.get("avisado") and not por_ntfy:
            av = _respaldo(almacen, "🔕 Se cortaron los avisos de la mesa",
                           "Google dio de baja los avisos de la app de la mesa. Tocá este aviso: se abre la app y se reactivan solos.", 5)
            if av or nuevo:
                corte["avisado"] = av
                almacen.put("push/corte", corte)
        if titulo and not por_ntfy:
            # 01/12: mientras la app no recibe avisos, cada aviso de ntfy recuerda que tocarlo los reactiva
            res["respaldo"] = _respaldo(almacen, titulo, f"{cuerpo}\n🔕 Los avisos de la app están cortados: tocá acá y se reactivan solos.", prio)
            if importante:
                _guardar_perdido(almacen, t, titulo, cuerpo)
        return res
    if (almacen.get("push/corte") or {}).get("desde"):
        almacen.put("push/corte", {})  # volvió a andar
    if not por_ntfy:
        _reenviar_perdidos(almacen, subs, t)
    if titulo and not por_ntfy:
        res["acuse"] = _esperar_acuse(almacen, desde_ms)
        tema = None if res["acuse"] else _tema(almacen)
        print(f"[push] acuse del celular: {'sí' if res['acuse'] else ('todavía no: queda pendiente' if tema else 'no')}")
        if tema:
            # si el de la ronda anterior también sigue sin acuse, ese ya no espera más: va por ntfy ahora
            vieja = _leer_fresco(almacen, "push/pendiente") or {}
            if vieja.get("t") and ((_leer_fresco(almacen, "push/acuse") or {}).get("t") or 0) < vieja["t"] - 5000:
                _respaldo(almacen, vieja.get("titulo") or titulo, vieja.get("texto") or cuerpo, vieja.get("prioridad") or prio)
            almacen.put("push/pendiente", {"t": desde_ms, "titulo": titulo[:120], "texto": cuerpo[:900], "prioridad": prio, "tema": tema,
                                            **({"click": _url_app()} if _url_app() else {})})
            res["pendiente"] = True
    return res
