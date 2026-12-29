"""29/12/2026 (segunda vuelta): qué titulares reales cambian con el arreglo de los leídos al revés. Google Noticias, sin IOL; no toca la mesa."""
import random, re, time, collections
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote_plus
import feedparser, requests
from mesa.agentes import mundo as M
from mesa.datos import gratis
ARG = ["Metrogas", "YPF", "Pampa Energía", "Banco Galicia", "Banco Macro", "BBVA Argentina", "Telecom Argentina", "Edenor", "Central Puerto", "Transportadora de Gas del Sur",
       "Transportadora de Gas del Norte", "Transener", "Aluar", "Ternium", "Loma Negra", "Cresud", "IRSA", "Mirgor", "Supervielle", "Molinos Río de la Plata", "Ledesma", "Comercial del Plata", "Edesur", "Arcor", "Techint"]
EN = [v[0] for k, v in M.EMPRESAS_CEDEAR.items() if k not in ("V", "C", "VALE")]
Q = []
for n in ARG:
    for x in ("", " (despidos OR demanda OR investigación OR paro OR multa OR quiebra)", " (descarta OR niega OR desmiente OR levantan OR rechazó OR desestimó)"): Q.append((n, x, "&hl=es-419&gl=AR&ceid=AR:es-419"))
for n in EN:
    for x in (" stock", " (lawsuit OR layoffs OR probe OR recall)", ' (lawsuit dismissed OR "no layoffs" OR "drops lawsuit" OR denies)'): Q.append((n, x, "&hl=en-US&gl=US&ceid=US:en"))
random.Random(1).shuffle(Q); est = collections.Counter()
def leer(z):
    n, x, loc = z
    if est["429"] > 5: return []
    time.sleep(1.2)
    try: r = requests.get("https://news.google.com/rss/search?q=" + quote_plus(f'"{n}"{x}') + loc, headers=gratis._UA, timeout=25)
    except Exception: est["error"] += 1; return []
    est[str(r.status_code)] += 1
    ts = [gratis._limpiar(e.get("title", "")).rsplit(" - ", 1)[0] for e in feedparser.parse(r.content).entries] if r.status_code == 200 else []
    return [t for t in ts if n.lower() in t.lower()]
with ThreadPoolExecutor(2) as ex: T = sorted({t for ts in ex.map(leer, Q) for t in ts})
nuevo = {t: M.signo(t) for t in T}
f = M._sin_negados; M._sin_negados = lambda t: t; viejo = {t: M.signo(t) for t in T}; M._sin_negados = f
c = [t for t in T if viejo[t][0] != nuevo[t][0]]
print("respuestas", dict(est), "| titulares distintos", len(T), "| malos antes", sum(v[0] < 0 for v in viejo.values()), "| cambian", len(c), dict(collections.Counter((viejo[t][0], nuevo[t][0]) for t in c)))
print("\n== CAMBIAN (todos)")
for t in c: print(f"- [{viejo[t][1]}] {t[:230]}")
cerca = [t for t in T if nuevo[t][0] < 0 and re.search(r"\b(no|sin|without|dismiss\w*|drop\w*|toss\w*|den(y|ies|ied)|nieg\w+|descart\w+|desmi\w+|rechaz\w+|desestim\w+|levant\w+|suspend\w+|evit\w+)\b", t, re.I)]
print(f"\n== SIGUEN MALOS y tienen palabras parecidas ({len(cerca)}; muestra de 90)")
for t in random.Random(2).sample(cerca, min(90, len(cerca))): print(f"- [{nuevo[t][1]}] {t[:230]}")
d = [t for t in T if nuevo[t][0] < 0 and nuevo[t][1].lower() == "demanda"]
print(f"\n== SIGUEN MALOS por 'demanda' ({len(d)}; muestra de 40)")
for t in random.Random(3).sample(d, min(40, len(d))): print("-", t[:230])
