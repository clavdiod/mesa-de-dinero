"""30/12/2026 (Clau: "quiero testear si sus pronósticos y reglas funcionan"): junta lo que la mesa dijo desde el 17/11 y los precios, para medirlo.
SOLO LECTURA (escritura bloqueada), sin IOL. El log de Actions es público: todo sale CIFRADO (solo la sesión de Claude tiene la clave)."""
import base64, json, zlib
from datetime import date, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto

PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAm/XShwFw+ENOLAvpZx/G
ipDt3Ord/KgZQqEdWRXW8Tc8nn34GdSUnGsS9KfjOC5iqiFGbqBt0Ppvs+y3fCoG
MLV8ba1DiqU1f5CP1PajR43mSKp8K9x2lBtrEjDAtBu44lfH85d9MZS7YQqHDf6g
Nfbgk59PRoWWnBvFfRpI403XXwP8e2J0RaGQbM1YBx/0McpM6Kh63QcPC9cIkk0L
fDz0b+biy7t4ZFXuc6om1F0qQvc3xE4GQg1oCRpd/MIYpOfTWVEaISFMxJLNM6Qu
JP+9oMA2t9DtFni/XCOMn+2ktU/rKEaNlv/LfhdGtHhME/s5T7R9LtO3YhWl7qF+
afhUR/TTiTWJXHUkVc6vg7dtKNh1IuOaAtmZV3CeyXMtEoQzEPbUMfyuaWkQeIfA
7wtjOZZzjaLgJGbVOXEGlkpMKGwZd0/kI3xcpd/ddRfWcbhItYkEJxARVeB589o6
xTWfU3CRYLSkajrsZuWO20aLkHbiIpl3tR2OZEQ9d7q1AgMBAAE=
-----END PUBLIC KEY-----"""


def no(*_, **__):
    raise RuntimeError("solo lectura")


a = almacen_por_defecto()
a.put = no
if isinstance(a, AlmacenWorker):
    a.s.put = a.s.post = a.s.delete = no

dias, d = [], date(2026, 11, 17)
while d <= date(2026, 12, 29):
    dias.append(d.isoformat())
    d += timedelta(days=1)
sen = {f: v for f in dias if (v := a.get(f"senales/{f}"))}
desc = {f: v for f in dias if "2026-11-23" <= f <= "2026-12-11" and (v := a.get(f"jefe/descartes/{f}"))}
props = [{k: v for k, v in p.items() if k != "decision_hora"} for p in a.get("registro/propuestas") or [] if p.get("fecha", "") >= "2026-11-17"]
lib = [x for x in a.get("pronosticos/libreta") or [] if x.get("fecha", "") >= "2026-11-17"]
pap = [x for x in a.get("papel/anticipo") or [] if x.get("fecha", "") >= "2026-11-17"]
cg = a.get("papel/compras_grandes") or []
rad = {f: v for f in dias if "2026-11-23" <= f <= "2026-12-11" and (v := a.get(f"radar/{f}"))}
tks = {s["ticker"] for v in sen.values() for s in v.values()} | {x["ticker"] for l in (props, lib, cg) for x in l} | {"SPY", "AL30", "AL30D", "GD30", "GD30D", "GGAL"}
c = CacheHistorico(a)
c.guardar = no
velas = {t: [[v.get(k) for k in ("fecha", "apertura", "maximo", "minimo", "cierre", "volumen", "fuente")] for v in c.velas(t) if v["fecha"] >= "2026-10-20"] for t in sorted(tks)}
panel = a.get("ui/panel") or {}
datos = {"senales": sen, "descartes": desc, "propuestas": props, "libreta": lib, "papel_anticipo": pap, "compras_grandes": cg, "radar": rad, "velas": velas,
         "stats": a.get("ranking/stats"), "tabla": a.get("ranking/tabla"), "sim": a.get("sim/resumen"), "sim_pos": a.get("sim/posiciones"),
         "ajuste_splits_en_memoria": sorted(c._sucio), "panel": panel, "juicios": a.get("historia/juicios_salida")}
print("::notice::tamaños " + json.dumps({k: len(v or []) for k, v in datos.items()}))
raw = zlib.compress(json.dumps(datos, ensure_ascii=False, default=str).encode(), 9)
k = Fernet.generate_key()
ck = serialization.load_pem_public_key(PUB).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
blob = base64.b64encode(ck).decode() + "." + Fernet(k).encrypt(raw).decode()
print(f"::notice::cifrado {len(blob)} caracteres")
print("CIFRADO-INICIO"); [print(blob[i:i + 8000]) for i in range(0, len(blob), 8000)]; print("CIFRADO-FIN")
