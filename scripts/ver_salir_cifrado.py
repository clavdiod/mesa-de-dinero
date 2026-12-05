"""05/12: cuál papel dio SALIR en la prueba en seco del juicio de salida. El log es público: sale cifrado con una
clave pública (solo quien tiene la privada lo lee)."""
import base64, json
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.cierre import manana
PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAxqlV5JVL53J3+09F1Y70
w7F9p3gKbgr7MjMPvUcConafJjWgz556e+2ChHz0Y8DZeFmGyqL/4/wItyCNCz5K
JEHk4+PQdLPLoGYTp19xxI8lbSlwzm+bnCrpF3vr4dzJHQfp0w+iRWVmAiJWNPYw
lBRQXGZvrVPnmgoveOvK3jhw738uN3UC+0GAUF6pyxWiURiQkdGUlFqLsNhG/V9q
sU09sZAP33I6iiB62r037FlCJaH973Yppofrb9V8+G/BqHNV9+pWKwIl+Fz1ZQoR
LFzugBG/1MY20tXWS6OlbZ8EMer9UcY1Xn9ov94mCTHX2hcOLoOZWBgs/XG+Buaf
6wIDAQAB
-----END PUBLIC KEY-----"""
inf = manana(simular=True) or {}
sal = [x["ticker"] for x in inf.get("juicios") or [] if x["juicio"] == "salir"]
lin = [l for l in inf.get("lineas") or [] if any(l.split(" ", 2)[1].rstrip(":") == t for t in sal)]
dat = json.dumps({"salir": sal, "lineas": lin}, ensure_ascii=False).encode()
f = Fernet.generate_key()
ck = serialization.load_pem_public_key(PUB).encrypt(f, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
print("::notice::CIFRADO " + base64.b64encode(ck).decode() + "." + Fernet(f).encrypt(dat).decode())
