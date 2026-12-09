"""05/12 (Clau: "¿ves posible que en un mes esté a 2.100?"): análisis completo de METR (analistas, noticias, balance,
debate, juicio de salida) y probabilidad histórica de tocar 2.100 en un mes. El log es público: sale cifrado."""
import base64, json, os
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.ia import IA
from mesa.nucleo.reloj import ahora
from mesa.datos.cache import CacheHistorico
from mesa.agentes import veredicto_alarma as va
PUB = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAxHtF69QL6OfRr/bPr5FF
9HMj7xGEU6zvO7tA2nHaaiAb+kf0Kn2p/SHv2w3qnctB31CuZ94NYbAcY3XNTodP
8yB8R4oX4uPUOi1N12764XOi5BSioxgo+NIW+jV38JN/sGV3tGpYsePMnrHJOSC4
W+isfR+iQCz2xymA3kSd4X0PcctASTxuFbeECoRZ71uBfoKpaxWEfqH1mcakLWlw
kTkIlh6YOE+9zrV3N5proKFUOFkZhG/eUvkIkpMdYvx2sbLXMh26IvZHuvsixGTa
O/kX8IKnpbxNnsc7B554pzNqlbulaIUpmvkYEi6GS4uFZEL0deti9w1bRGcB93EW
/wIDAQAB
-----END PUBLIC KEY-----"""
TK, META = "METR", float(os.environ.get("META", "2100"))
a = almacen_por_defecto(); hoy = ahora().date()
est = {**(a.get("ui/estado") or {}), "reglas_historia": a.get("historia/reglas_salida"), "juicios_eval": a.get("historia/juicios_eval")}
c = next((x for x in a.get("usuario/cartera") or [] if str(x.get("ticker", "")).upper() == TK), {"ticker": TK})
vs = [v for v in CacheHistorico(a).velas(TK) if v.get("cierre")]
pr = float(((est.get("precios") or {}).get(TK) or {}).get("ultimo") or vs[-1]["cierre"])
t_ = (a.get("ui/panel") or {}).get("titulos", {}).get(TK) or []
out = {"panel_hora": (a.get("ui/panel") or {}).get("hora"), "panel": t_[:4], "precio": pr, "fecha_precio": vs[-1]["fecha"] if vs else None, "compra": c.get("precio"), "vence": c.get("vence"),
       "objetivo": c.get("objetivo_idea"), "proyeccion": (est.get("proyeccion_cartera") or {}).get(TK),
       "seguimiento": {k: v for k, v in ((est.get("seguimiento_cartera") or {}).get(TK) or {}).items() if k in ("salida", "sugerida", "titular", "objetivo", "vence")},
       "noticias": [s.get("texto") for s in est.get("senales") or [] if s.get("ticker") == TK and s.get("agente") in ("noticias", "hechos_emisor", "calificadoras")]}
try:
    ex = va.extras_de(a, TK, hoy)
    out["balance"] = ex.get("balance")
    deb = va.armar_debate(TK, c, est, ex, IA())
    out["debate"] = deb
    v = va.diario(TK, c, pr, est, ex, deb)
    out["veredicto"] = {k: v[k] for k in ("veredicto", "texto", "motivos_salir", "motivos_seguir")}
except Exception as e:
    out["error"] = str(e)
# historia del propio papel: ¿cuántas veces tocó +X% en 21 ruedas? (todas, y cuando venía de subir 10%+ en el mes)
ratio = META / pr
cl = [v["cierre"] for v in vs]; mx = [v.get("maximo") or v["cierre"] for v in vs]; mn = [v.get("minimo") or v["cierre"] for v in vs]
def stats(idx):
    t = [i for i in idx if i + 21 < len(cl)]
    if not t: return None
    toca = sum(max(mx[i + 1:i + 22]) >= cl[i] * ratio for i in t)
    cierra = sum(cl[i + 21] >= cl[i] * ratio for i in t)
    cae = sum(min(mn[i + 1:i + 22]) <= cl[i] * 0.9 for i in t)
    return {"casos": len(t), "toca_meta_pct": round(toca / len(t) * 100), "termina_arriba_meta_pct": round(cierra / len(t) * 100),
            "cae_10_pct": round(cae / len(t) * 100), "ret_mediana_pct": round(sorted(cl[i + 21] / cl[i] - 1 for i in t)[len(t) // 2] * 100, 1)}
r20 = cl[-1] / cl[-21] - 1 if len(cl) > 21 else None
out["historia"] = {"ruedas": len(cl), "desde": vs[0]["fecha"] if vs else None, "meta_pct": round((ratio - 1) * 100, 1), "r20_hoy_pct": round(r20 * 100, 1) if r20 is not None else None,
                   "todas": stats(range(20, len(cl))), "tras_subir_10": stats([i for i in range(20, len(cl)) if cl[i] / cl[i - 20] - 1 >= 0.10]),
                   "tras_caer_10": stats([i for i in range(20, len(cl)) if cl[i] / cl[i - 20] - 1 <= -0.10])}
dat = json.dumps(out, ensure_ascii=False, default=str).encode()
f = Fernet.generate_key()
ck = serialization.load_pem_public_key(PUB).encrypt(f, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
tot = base64.b64encode(ck).decode() + "." + Fernet(f).encrypt(dat).decode()
for i in range(0, len(tot), 900):  # el log corta las líneas largas
    print(f"CIFRADO{i // 900:03d} " + tot[i:i + 900])
