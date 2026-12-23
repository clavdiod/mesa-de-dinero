"""22/12/2026 (Clau, con su ok): sube la alarma de las ganadoras que tenían la alarma de venta debajo de la compra.
Regla: van +15% o más y su alarma más alta está debajo de la compra -> alarma nueva 12% abajo del máximo desde la compra (o el
nivel que ya proponía "Decidir"). La que va +50% o más: máximo / 1,2. Van con dejar_correr=True: al tocar NO dicen salir, la mesa
analiza con todos los agentes y el supervisor da o no el ok (veredicto_alarma). La alarma del plan queda.
Además saca mantener_decidido de esas ganadoras: con esa marca el análisis diario no podía decir vender.
El log es público: solo imprime cantidades; el detalle sale cifrado. PROBAR=1 no escribe."""
import base64, json, os, zlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos.cache import CacheHistorico

PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAtrgFzuCzWKVMPNsQNeTF
Renn4SSORzE2IQ0slzzL/GOHFcefrgGmkTVmdFJgIR5Z2RCG8o9FEWsYCdiSccEM
92EydxDfJaZuBMB3UL3FXUSizYfZONxr3hCpCj/eo34PSs87x54nJNFG+DGZ5CeQ
E8zHGtEoeNZHXdPc/SnLzZQ49E/FuUiQEeWmlYjt4viT1MPytrMAnUdcnHhKcg1y
2+DxnSv5DUZhy+l3qUeUh+UMgI7CP2yubhKZxlyD0NIyklg9JAa319WvV1cA+pBT
fFG8VAhLO9FYoopfTInHifo5FJF6Wd+3ifIt611vxf8AVbnqn0tOiEDpW19kGQ5z
oQIDAQAB
-----END PUBLIC KEY-----"""
HOY = "2026-12-22"


def aplicar(cart, seg, velas):
    cambios = []
    for c in cart:
        tk, compra = str(c.get("ticker") or "").upper(), float(c.get("precio") or 0)
        bajas = [a for a in c.get("alertas") or [] if a.get("tipo") == "baja" and a.get("nivel")]
        if not (compra and c.get("fecha") and bajas) or c.get("largo_plazo") or c.get("vender_en"):
            continue
        v = velas(tk)
        if not v:
            continue
        px = float(v[-1]["cierre"])
        mx = max([float(x.get("maximo") or x["cierre"]) for x in v if x["fecha"] > c["fecha"]] or [px])
        g, alta = px / compra - 1, max(float(a["nivel"]) for a in bajas)
        if g >= 0.5:
            nivel = mx / 1.2
        elif g >= 0.15 and alta < compra:
            op = [o.get("nivel") for o in (seg.get(tk) or {}).get("opciones") or [] if o.get("accion") == "subir_stop" and o.get("nivel")]
            nivel = float(op[0]) if op else mx * 0.88
        else:
            continue
        nivel = float(int(nivel // 5 * 5))
        if not max(alta, compra) < nivel < px * 0.97:
            continue
        antes = [a["nivel"] for a in bajas]
        c["alertas"] = [a for a in c["alertas"] if not (a.get("tipo") == "baja" and a.get("dejar_correr"))]
        c["alertas"].append({"id": f"stop-{tk}-2212", "tipo": "baja", "nivel": nivel, "moneda": "ARS", "creada": HOY,
                             "nota": "Stop (lo subiste el 22/12): la mesa analiza si conviene vender o mantener.", "dejar_correr": True})
        dec = c.pop("mantener_decidido", None)
        cambios.append({"ticker": tk, "precio": px, "maximo": mx, "antes": antes,
                        "ahora": [a["nivel"] for a in c["alertas"] if a.get("tipo") == "baja"], "mantener_quitado": dec})
    return cambios


def main():
    a = almacen_por_defecto()
    cart = a.get("usuario/cartera") or []
    n = len(cart)
    cambios = aplicar(cart, (a.get("ui/estado") or {}).get("seguimiento_cartera") or {}, CacheHistorico(a).velas)
    if cambios and not os.environ.get("PROBAR"):
        a.put("usuario/cartera", cart)
        cart = almacen_por_defecto().get("usuario/cartera") or []
    k = Fernet.generate_key()
    ck = serialization.load_pem_public_key(PUB).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    raw = zlib.compress(json.dumps({"cambios": cambios, "cartera": cart}, ensure_ascii=False).encode(), 9)
    blob = base64.b64encode(ck).decode() + "." + Fernet(k).encrypt(raw).decode()
    print(f"::notice::{len(cambios)} alarmas subidas, {n} papeles antes, {len(cart)} después")
    print("CIFRADO-INICIO"); [print(blob[i:i + 4000]) for i in range(0, len(blob), 4000)]; print("CIFRADO-FIN")


if __name__ == "__main__":
    main()
