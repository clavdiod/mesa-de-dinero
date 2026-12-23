"""23/12/2026 (revisión completa de la cartera): junta cartera, revisión de la mañana, debates, noticias y la propuesta de hoy para que Claude la lea.
El log de Actions es público: todo sale CIFRADO con una clave pública (solo la sesión de Claude tiene la privada)."""
import base64, json, os, zlib
from datetime import date
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos.cache import CacheHistorico

PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA4voWXL7cS6FtT440qZLI
nq27ByFnxIZtz0Y51/jUPJ1WlUlb4oOtnxp7omWWSq+Gb73ddj9hmM5uexDLGAkf
07tFAXTo/Wn/eJrsie7r1nF3nmrVRnaiRKaUh5b6EDP7SgEI4Q3e5QxXWkkTxsL7
WctJ5sNvswH3pLGdgp+OQSSkKE4Jp6m8pCXKIcr2HAUxMYMZRJB3im9eEQsq285e
zeYIyW6YEEbhyUS5jmCkHpYKpoTHFHOmNFyL4uwKo96NdkchJwpjLvoar5L4MfQt
OTitQ1fZ7HbXD5Rdg25fgeZ/wmoUcY9f/Fd1Q7ZtMm3j5JL0q8F/qHt+SO7y3t7W
SwIDAQAB
-----END PUBLIC KEY-----"""
a = almacen_por_defecto()
h = date.today().isoformat()
cart = a.get("usuario/cartera") or []
tks = {str(c.get("ticker") or "").upper() for c in cart} | {"YPFD", "VIST"}
est = a.get("ui/estado") or {}
deb = a.get("ui/debates") or {}
mu = est.get("mundo") or {}
pap = (a.get("mundo/papeles") or {}).get("papeles") or {}
datos = {
    "hora": est.get("hora"), "clima": est.get("clima"),
    "cartera": cart,
    "revision": a.get("cartera/revision_manana"),
    "comite": est.get("comite"),
    "propuestas_hoy": [p for p in (a.get("registro/propuestas") or []) if p.get("fecha") == h],
    "debates": {t: {k: (deb.get(t) or {}).get(k) for k in ("supervisor", "precio", "plan", "fecha", "hora", "favor", "contra", "neutral", "debate")} for t in tks if t in deb},
    "proyeccion": {t: v for t, v in (est.get("proyeccion_cartera") or {}).items() if t in tks},
    "seguimiento": {t: v for t, v in (est.get("seguimiento_cartera") or {}).items() if t in tks},
    "noticias": [e for e in (mu.get("empresas") or []) if e.get("ticker") in tks],
    "papeles": {t: pap.get(t) for t in tks if t in pap},
    "lista": a.get("usuario/lista"),
    "estado_claves": sorted(est.keys()),
    "estado_cartera": {k: est.get(k) for k in est if "cartera" in k and k not in ("proyeccion_cartera", "seguimiento_cartera")},
    "salida_manana": a.get("cartera/salida_manana"),
    "juicios": a.get("historia/juicios_salida"),
    "precios": {t: (est.get("precios") or {}).get(t) for t in tks},
    "veredicto": a.get("cartera/veredicto_dia"),
    "ciclo": a.get("ciclo/termometro"),
    "capital": a.get("usuario/capital"),
    "velas": {t: [{k: v.get(k) for k in ("fecha", "cierre", "maximo", "minimo")} for v in CacheHistorico(a).velas(t)[-60:]] for t in tks},
}
raw = zlib.compress(json.dumps(datos, ensure_ascii=False, default=str).encode(), 9)
k = Fernet.generate_key()
ck = serialization.load_pem_public_key(PUB).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
blob = base64.b64encode(ck).decode() + "." + Fernet(k).encrypt(raw).decode()
print(f"::notice::cifrado {len(blob)} caracteres, {len(cart)} papeles")
print("CIFRADO-INICIO"); [print(blob[i:i + 4000]) for i in range(0, len(blob), 4000)]; print("CIFRADO-FIN")
