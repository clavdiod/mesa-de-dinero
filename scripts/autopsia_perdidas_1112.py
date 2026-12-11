"""11/12/2026: Clau pide analizar las posiciones en pérdida (VIST, MRVL, BBAR, IBIT, BAF27, TSM, NBIS, NVDA, YPFD).
Junta cartera, propuestas de la mesa, decisiones, operaciones, debates y fichas de esos papeles para que Claude los lea.
El log de Actions es público: todo sale CIFRADO con una clave pública (solo la sesión de Claude tiene la privada)."""
import base64, json, zlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.nucleo.almacen import almacen_por_defecto

PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAyu5AsO1cWOkpWntwU9th
e8Bp0Oy4TZ4vwhG0/wxdv8gz7qGxcEhCINlwCI9xuBOaUnAeDUxIb8zPYMxnnZr3
a8erT3TiruEmknbPHVn0j0pz19FSc+PmNaxxzy5L8rn498Zu6jZgGs3HSd2YXZcL
22VCqHPTVbdmuzcv5VC3ToHmWjqhWepRwpa1piBN7Qx49OOE8uOd2e0ymFmhwBll
v/XEZglG88M24grOdcoChrzM99BJC49R2AQs8a98KtiwOIxB3uuUVONnnueHhHH9
6QjWFXgS9UYa94AKYFbdIRAMLJZ/xsqkcmge34VlHjGAIJQ8SzWP0C9rpddT7y5C
XQIDAQAB
-----END PUBLIC KEY-----"""
TKS = {"VIST", "MRVL", "BBAR", "IBIT", "BAF27", "TSM", "NBIS", "NVDA", "YPFD"}
a = almacen_por_defecto()
est = a.get("ui/estado") or {}
deb = a.get("ui/debates") or {}
pap = (a.get("mundo/papeles") or {}).get("papeles") or {}
props = a.get("registro/propuestas") or []
dec = a.get("usuario/decisiones") or {}
mias = [p for p in props if str(p.get("ticker") or "").upper() in TKS]
datos = {
    "hora": est.get("hora"), "riesgo_pais": est.get("riesgo_pais"),
    "cartera": [c for c in (a.get("usuario/cartera") or []) if str(c.get("ticker") or "").upper() in TKS],
    "propuestas": mias,
    "decisiones": {p["id"]: dec.get(p["id"]) for p in mias if p.get("id") in dec},
    "operaciones": [o for o in (a.get("usuario/operaciones") or []) if isinstance(o, dict) and str(o.get("ticker") or "").upper() in TKS],
    "decisiones_cartera": a.get("usuario/decisiones_cartera"),
    "revision": a.get("cartera/revision_manana"),
    "debates": {t: deb.get(t) for t in TKS if t in deb},
    "proyeccion": {t: v for t, v in (est.get("proyeccion_cartera") or {}).items() if t in TKS},
    "seguimiento": {t: v for t, v in (est.get("seguimiento_cartera") or {}).items() if t in TKS},
    "papeles": {t: pap.get(t) for t in TKS if t in pap},
    "lista": [x for x in (a.get("usuario/lista") or []) if isinstance(x, dict) and str(x.get("ticker") or "").upper() in TKS],
    "ons": a.get("usuario/ons"),
    "n_propuestas_total": len(props),
}
raw = zlib.compress(json.dumps(datos, ensure_ascii=False, default=str).encode(), 9)
k = Fernet.generate_key()
ck = serialization.load_pem_public_key(PUB).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
blob = base64.b64encode(ck).decode() + "." + Fernet(k).encrypt(raw).decode()
print(f"::notice::cifrado {len(blob)} caracteres, {len(mias)} propuestas")
print("CIFRADO-INICIO"); [print(blob[i:i + 4000]) for i in range(0, len(blob), 4000)]; print("CIFRADO-FIN")
