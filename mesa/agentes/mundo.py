"""23. Corresponsal: lo que pasa en el mundo y en las empresas, antes de que llegue al precio.

Lee cada 30 minutos portales y diarios del mundo y de Argentina (Reuters, Bloomberg, CNBC, BBC, Al Jazeera,
Ámbito, Cronista, Infobae, La Nación, iProUP...; Google Noticias en español e inglés) y busca dos cosas:

1) Temas del mundo que mueven precios: clima de guerra en el Golfo (sube el petróleo y el oro), la OPEP recorta,
   la Reserva Federal baja o sube tasas, aranceles, estímulo en China, sequía, Vaca Muerta, el FMI...
   Cada tema tiene su "mapa de efectos": qué papeles suben y cuáles bajan.
   Además, un detector general por país: si de golpe aparecen muchos titulares de un país con palabras de crisis
   (se desploma la bolsa o la moneda, default, golpe, elecciones con mala reacción, terremoto...) o de alivio, es un
   "sacudón" aunque nadie haya armado ese tema: pega en los papeles ligados a ese país y, si es vecino, en los bonos.
2) Empresas: rumores y hechos (cierra sucursales, despidos, concurso, nuevo desarrollo, inversión, adquisición).

Para no reaccionar a un solo titular, un tema necesita aparecer en al menos 2 titulares distintos (o 1 de una fuente
grande). Un rumor pesa menos que un hecho. Lleva su propia estadística por tema: si un tema no anticipa bien el
precio, se silencia solo; si acierta, pesa más.
Redes sociales (X): su lectura automática es paga, así que no se usa; los portales levantan lo importante en minutos.
"""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from ..nucleo.modelos import Senal

FUENTES_RSS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://feeds.bbci.co.uk/news/business/rss.xml",
    "https://www.aljazeera.com/xml/rss/all.xml",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
    "https://feeds.marketwatch.com/marketwatch/topstories/",
    "https://www.ambito.com/rss/pages/economia.xml",
    "https://www.ambito.com/rss/pages/finanzas.xml",
    "https://www.cronista.com/files/rss/finanzas-mercados.xml",
    "https://www.cronista.com/files/rss/economia.xml",
    "https://www.infobae.com/arc/outboundfeeds/rss/category/economia/",
    "https://www.lanacion.com.ar/arc/outboundfeeds/rss/category/economia/",
    "https://www.iproup.com/rss",
]
# búsquedas en Google Noticias (agrupa Reuters, Bloomberg, AP, FT, WSJ y diarios locales)
BUSQUEDAS_EN = ["world markets today", "emerging markets selloff", "currency plunges", "election markets reaction", "stocks plunge country",
                "Latin America markets", "oil prices Middle East", "Strait of Hormuz", "OPEC output", "Federal Reserve rates", "tariffs trade war",
                "China stimulus", "stock market today", "Reuters business", "VIX volatility spike", "Wall Street selloff fear"]
BUSQUEDAS_ES = ["mercados internacionales hoy", "mercados emergentes", "elecciones mercados reacción", "se desploma la moneda",
                "bolsas de América Latina", "petróleo Medio Oriente", "Wall Street hoy", "pánico en Wall Street", "empresa cierra sucursales Argentina", "despidos empresa Argentina",
                "Vaca Muerta inversión", "nuevo desarrollo empresa argentina"]
FUENTES_GRANDES = ("reuters", "bloomberg", "cnbc", "bbc", "financial times", "wsj", "wall street journal", "ap news", "associated press",
                   "ámbito", "ambito", "cronista", "infobae", "la nación", "lanacion", "clarín", "clarin")

PETROLEO = ["YPFD", "VIST", "PAMP", "XOM", "CVX", "OXY", "PBR", "SLB"]
ORO = ["GLD", "GOLD", "NEM"]
DEFENSA = ["LMT", "RTX", "NOC"]
BRASIL = ["PBR", "VALE", "ITUB", "BBD", "NU", "XP", "STNE", "PAGS", "MELI", "EWZ", "ERJ", "SID", "GGB", "BSBR", "ABEV"]
INDICES = ["SPY", "QQQ", "DIA"]
EMERGENTES = ["EWZ", "GGAL", "BMA", "YPFD"]


def _r(p: str) -> re.Pattern:
    return re.compile(p, re.I)


# tema: (nombre, [patrones que deben aparecer TODOS], efectos {ticker: dirección}, fuerza base, explicación)
TEMAS = [
    ("tension_golfo", "Clima de guerra en Medio Oriente / el Golfo",
     [_r(r"guerra|ataque|atac|misil|bombarde|escalada|bloqueo|represalia|\bwar\b|attack|airstrike|strikes? on|missile|escalat|retaliat|drone|blockade|seiz"),
      _r(r"ir[aá]n|golfo p[eé]rsico|ormuz|hormuz|arabia saud|saudi|hut[ií]|houthi|persian gulf|red sea|mar rojo|tanker|buque petrolero|petrolero")],
     {**{t: 1 for t in PETROLEO + ORO + DEFENSA}, **{t: -1 for t in INDICES}}, 0.45,
     "Si hay riesgo de que se corte el petróleo del Golfo, sube el crudo (petroleras), sube el oro y la defensa; las bolsas se cubren."),
    ("opep_recorta", "La OPEP recorta producción",
     [_r(r"opep|opec"), _r(r"recort\w* (de )?(la )?producci|recorte de producci|production cuts?|output cuts?|cuts? (output|production)|curb (output|production)")], {t: 1 for t in PETROLEO}, 0.4,
     "Menos oferta de petróleo: sube el crudo y las petroleras."),
    ("petroleo_baja", "Baja el petróleo (más oferta o se calma el conflicto)",
     [_r(r"petr[oó]leo|crudo|brent|wti|\boil\b|opep|opec|alto el fuego|ceasefire|tregua|acuerdo de paz|peace deal"),
      _r(r"cae|caen|baja|desplom|hunde|plunge|slump|tumble|fall|drop|aument\w* (la )?producci|raise output|boost output|alto el fuego|ceasefire|tregua|acuerdo de paz|peace deal")],
     {t: -1 for t in PETROLEO}, 0.35, "Petróleo más barato: pierden las petroleras."),
    ("petroleo_sube", "Sube el petróleo",
     [_r(r"petr[oó]leo|crudo|brent|wti|\boil\b"), _r(r"sube|suben|dispara|salta|trepa|surge|jump|soar|rall|spike|climb")],
     {t: 1 for t in PETROLEO}, 0.3, "Crudo más caro: ganan las petroleras (YPF, Vista, Pampa y las de EE.UU.)."),
    ("fed_baja", "La Reserva Federal baja (o va a bajar) tasas",
     [_r(r"\bfed\b|reserva federal|federal reserve|powell"), _r(r"baja|recort|rebaj|cut|dovish|ease|lower rates")],
     {**{t: 1 for t in INDICES + EMERGENTES}, "AL30": 1, "GD30": 1}, 0.35,
     "Tasas más bajas en EE.UU.: entra plata a acciones y a emergentes como Argentina."),
    ("fed_sube", "La Reserva Federal sube tasas o se endurece",
     [_r(r"\bfed\b|reserva federal|federal reserve|powell"), _r(r"sube las tasas|subida de tasas|hike|hawkish|endurec|raise rates|higher for longer")],
     {**{t: -1 for t in INDICES + EMERGENTES}, "AL30": -1, "GD30": -1}, 0.35,
     "Tasas más altas en EE.UU.: sale plata de acciones y de emergentes."),
    ("aranceles", "Aranceles / guerra comercial",
     [_r(r"arancel|tariff|guerra comercial|trade war|aduaner")], {**{t: -1 for t in INDICES}, "BABA": -1, "FXI": -1, "AAPL": -1}, 0.3,
     "Más aranceles: golpean a las bolsas y a China."),
    ("china_estimulo", "Estímulo económico en China",
     [_r(r"china|chin[ao]s|beijing|pek[ií]n"), _r(r"est[ií]mulo|stimulus|rescate|bazooka")], {"VALE": 1, "BABA": 1, "FXI": 1, "RIO": 1}, 0.35,
     "China gasta más: suben metales y acciones chinas."),
    # 19/11 (idea de Clau): el miedo del mercado se lee en los titulares antes de que suba VXX. Queda EN OBSERVACIÓN:
    # se anota y se mide solo (mundo/stats), pero no vota hasta tener 10 casos y que haya acertado (ver OBSERVACION).
    ("miedo_mercado", "Miedo en el mercado (sube la volatilidad)",
     [_r(r"wall street|stocks?|acciones|bolsas?|nasdaq|s&p|dow|markets?|mercados?|\bvix\b|volatil"),
      _r(r"\bvix\b|volatility (spike|surge|jump|soar)|fear|panic|p[aá]nico|miedo|sell-?off|rout|plunge|tumble|crash|desplom|derrumb|se hunde|turmoil|jitters")],
     {"VXX": 1, "SH": 1, "PSQ": 1}, 0.35,
     "Con miedo en el mercado suben las coberturas (VXX, SH). Ojo: duran poco, VXX pierde valor con el tiempo."),
    ("recesion_eeuu", "Miedo a recesión en EE.UU.",
     [_r(r"recesi[oó]n|recession"), _r(r"ee\.?\s?uu|estados unidos|\bu\.?s\.?\b|american|wall street")],
     {**{t: -1 for t in INDICES}, **{t: 1 for t in ORO}}, 0.3, "Con miedo a recesión bajan las bolsas y sube el oro."),
    ("chips_restriccion", "Restricciones a chips / semiconductores",
     [_r(r"chip|semiconductor|nvidia"), _r(r"restric|prohib|\bban\b|export control|controles? (a la|de) export")],
     {"NVDA": -1, "AMD": -1, "TSM": -1, "AVGO": -1}, 0.35, "Menos ventas de chips a China: pierden los fabricantes."),
    ("vaca_muerta", "Buenas noticias de Vaca Muerta / energía",
     [_r(r"vaca muerta|\brigi\b|neuqu[eé]n|argentina lng|\bypf\b"), _r(r"inversi[oó]n|descubr|r[eé]cord|aprob|inaugur|export|acuerdo|firm")],
     {"YPFD": 1, "VIST": 1, "PAMP": 1, "TGSU2": 1, "TGNO4": 1}, 0.35, "Más inversión y producción en Vaca Muerta: ganan YPF, Vista, Pampa y las transportadoras."),
    ("fmi", "Acuerdo o desembolso del FMI",
     [_r(r"\bfmi\b|\bimf\b|fondo monetario"), _r(r"desembols|acuerdo|aprob|approv|disburs|waiver|revisi[oó]n aprob")],
     {"AL30": 1, "GD30": 1, "GD35": 1, "GGAL": 1, "BMA": 1}, 0.35, "Más dólares y respaldo del FMI: suben bonos y bancos."),
    ("sequia", "Sequía / problemas en la cosecha argentina",
     [_r(r"sequ[ií]a|drought|helada|inundaci"), _r(r"campo|cosecha|soja|ma[ií]z|trigo|agro|crop|harvest")], {"CRES": -1}, 0.3,
     "Menos cosecha: menos dólares y pierde el agro."),
    ("huracan_golfo", "Huracán en el Golfo de México",
     [_r(r"hurac[aá]n|hurricane|tormenta tropical|tropical storm"), _r(r"golfo de m[eé]xico|gulf of mexico|texas|louisiana|luisiana")],
     {t: 1 for t in ["XOM", "CVX", "OXY", "YPFD", "VIST"]}, 0.25, "Un huracán frena pozos y refinerías del Golfo: sube el crudo."),
]

# empresas: palabras para reconocerlas en titulares (además de las de config/emisores.yaml)
EMPRESAS_CEDEAR = {
    "AAPL": ["apple"], "MSFT": ["microsoft"], "GOOGL": ["google", "alphabet"], "AMZN": ["amazon"], "META": ["meta platforms", "facebook", "instagram"],
    "TSLA": ["tesla"], "NVDA": ["nvidia"], "AMD": ["amd"], "INTC": ["intel"], "MELI": ["mercado libre", "mercadolibre"], "KO": ["coca-cola", "coca cola"],
    "PEP": ["pepsico"], "MCD": ["mcdonald"], "WMT": ["walmart"], "DIS": ["disney"], "NFLX": ["netflix"], "BA": ["boeing"], "JPM": ["jpmorgan", "jp morgan"],
    "BAC": ["bank of america"], "C": ["citigroup", "citibank"], "GS": ["goldman sachs"], "XOM": ["exxon"], "CVX": ["chevron"], "PBR": ["petrobras"],
    "VALE": ["vale s.a", "minera vale"], "BABA": ["alibaba"], "TSM": ["tsmc", "taiwan semiconductor"], "PFE": ["pfizer"], "JNJ": ["johnson & johnson"],
    "MRNA": ["moderna"], "NKE": ["nike"], "SBUX": ["starbucks"], "UBER": ["uber"], "SPOT": ["spotify"], "PYPL": ["paypal"], "V": ["visa inc"],
    "MA": ["mastercard"], "ORCL": ["oracle"], "CRM": ["salesforce"], "ADBE": ["adobe"], "AVGO": ["broadcom"], "QCOM": ["qualcomm"], "MSTR": ["microstrategy", "strategy inc"],
    "COIN": ["coinbase"], "GLOB": ["globant"], "DESP": ["despegar"], "LMT": ["lockheed"], "RTX": ["raytheon", "rtx corp"], "NOC": ["northrop"],
    "SLB": ["schlumberger", "slb"], "OXY": ["occidental"], "NEM": ["newmont"], "GOLD": ["barrick"], "HMY": ["harmony gold"], "ARCO": ["arcos dorados"],
}
NEGATIVO = _r(r"cierra (sus |las )?sucursal|cierre de (sus )?sucursal|cierra (su |la )?planta|cierre de (la )?planta|despid|cesant|concurso preventivo|"
              r"quiebra|default|incumpl|renunci[aó] (el|la) (ceo|presidente)|investigaci[oó]n|allanamiento|multa|demanda|sanci[oó]n|suspende|"
              r"huelga|paro\b|hackeo|ciberataque|retira del mercado|recall|ca[ií]da de (las )?ventas|pérdida|perdi[oó]|layoff|bankrupt|lawsuit|"
              r"probe|material weakness|debilidad(es)? material|late[- ]filing|delays? (its |the )?(10-?[qk]|annual report|quarterly report)|restat(e|es|ement)|reexpres|\bfined\b|\b(eu|sec|ftc|doj|regulators?|commission|watchdog)\s+fines?\b|\bfines?\s+(of|for|over|totaling)\b|(\bpays?|\bfaces?|record|antitrust|regulatory)\s+(an?\s+)?(\$[\d.,]+\s*(million|billion|bn|m)?\s+)?fines?\b|\$[\d.,]+\s*(million|billion|bn|m)?\s+fines?\b|recall|downgrade|cuts? (its |the )?(price )?target|lowers? (its |the )?(price )?target|(fell|falls|plunges?|sinks?|tumbles?) \d+%|"
              r"recorta (el |su )?precio objetivo|baja (el |su )?precio objetivo|se desploma|rebaja (la )?calificaci|profit warning|cuts? jobs|closes? stores|plant closure")
POSITIVO = _r(r"nuevo desarrollo|descubr|inversi[oó]n de|invertir[aá]|adquiere|adquisici[oó]n|compra (de|a) |acuerdo con|contrato|"
              r"(ganancias?|ventas|producci[oó]n|facturaci[oó]n) r[eé]cord|r[eé]cord de (ganancias|ventas|producci[oó]n)|"
              r"aprob|lanza|lanzamiento|expansi[oó]n|abre (nuevas|una nueva)|inaugur|dividendo|recompra|ganancia r[eé]cord|supera (las )?expectativas|"
              r"beats? (estimates|expectations)|raises? (its |the )?(price )?target|(jumps?|soars?|surges?|rallies) \d+%|sube (el |su )?precio objetivo|record (profit|revenue|sales)|approval|breakthrough|buyback|acquires?|partnership|upgrade|raises guidance")
# 22/12 (Clau, METR: "Manzano frena la compra de Metrogas por la explosión de Lanús" contaba como buena noticia por "compra de"):
# algo bueno que se frena, se suspende o se cae es una mala noticia. Solo si lo frenado es un negocio, no "frena la caída".
_TRATO = (r"(?:compra|adquisici[oó]n|toma de control|operaci[oó]n|fusi[oó]n|acuerdo|contrato|inversi[oó]n|expansi[oó]n|lanzamiento|"
          r"aprobaci[oó]n|dividendo|recompra|traspaso|venta de (?:la |su |sus )?(?:empresa|compa[nñ][ií]a|participaci[oó]n|acciones|activos?))")
_DEAL = r"(?:acquisition|merger|takeover|deal|buyout|buyback|dividend|contract|partnership|approval|expansion|investment|launch)"
FRENO = _r(r"\b(?:fren(?:a|an|[oó]|aron|ada|ado)|suspend(?:e|en|i[oó]|ieron|ida|ido)|cancel(?:a|an|[oó]|aron|ada|ado)|posterg(?:a|an|[oó]|aron)|"
           r"paraliz(?:a|an|[oó]|aron)|trab(?:a|an|[oó]|aron)|rechaz(?:a|an|[oó]|aron)|desist(?:e|en|i[oó])(?: de)?|pone[n]? en (?:suspenso|duda)|puso en (?:suspenso|duda))"
           r"\s+(?:(?:la|el|las|los|su|sus|una|un|toda|parte|de|del|con|millonaria|mega|nueva)\s+){0,3}" + _TRATO + r"\b|"
           r"\bse (?:cae|cay[oó]) (?:la|el|su) " + _TRATO + r"\b|"
           r"\b(?:halts?|halted|suspends?|suspended|blocks?(?! (?:deal|trade|in|\d))|blocked|scraps?|scrapped|cancels?|cancell?ed|delays?(?! in)|delayed|abandons?|abandoned|"
           r"calls? off|called off|walks? away from|pauses?|paused|rejects?|rejected|terminates?|terminated)\s+(?:[\w$.,'’&-]+\s+){0,4}?" + _DEAL + r"\b")
RUMOR = _r(r"rumor|versiones|trascendi[oó]|seg[uú]n fuentes|analiza|evaluar[ií]a|podr[ií]a|reportedly|sources say|people familiar|considering|in talks")


# 29/12 (Clau): titulares que la mesa leía al revés: "Adobe pledges no companywide layoffs" o "se cae la demanda contra X" contaban como malas.
# Lo malo que se niega o se termina deja de contar. SOLO pasa de mala a neutra, nunca a buena; y ante la duda sigue siendo mala
# ("no descarta despidos", "para evitar la quiebra", "seeks to dismiss lawsuit", "appeals dismissed lawsuit").
_MALO_EN = r"(?:layoffs?|job cuts|bankruptcy|default|recalls?|plant closures?)"
_REL_EN = r"(?:(?:company-?\s?wide|mass|more|further|new|additional|major|planned|immediate|any|plans? for|plans? of|reports? of|rumou?rs? of|talk of)\s+){0,3}"
_MALO_ES = r"(?:despidos?|cesant[ií]as?|quiebra|default|cierre de (?:la |su )?planta|huelga|paro|concurso preventivo|incumplimientos?)\b"
_REL_ES = (r"(?:(?:el|la|los|las|un|una|m[aá]s|nuevos|nuevas|masivos|posibles|eventuales|por ahora|haber|que haya|realizar|hacer|efectuar|"
           r"entrar en|caer en|ir a|riesgo de|versiones de|rumores de)\s+){0,4}")
NEGADO = _r(r"(?<!\bnot )(?<!n[’']t )\b(?:no|without|avoids?|avoided|averts?|averted|rules out|ruled out|denies|denied)\s+" + _REL_EN + _MALO_EN + r"\b|"
            r"(?<!\bno )(?<!\bno se )\b(?:no (?:habr[aá]n?|hay|hubo|prev[eé]n?|planean?|contemplan?)|sin|descarta(?:n|ron)?|descart[oó]|niegan?|neg[oó]|desmienten?|desminti[oó]|"
            r"evita(?:n|ron)?|evit[oó]|suspenden?|suspendi[oó]|frenan?|fren[oó]|levantan?|levant[oó]|levantaron)\s+" + _REL_ES + _MALO_ES + r"|"
            # demanda de clientes, no de la Justicia
            r"\b(?:alta|fuerte|mayor|creciente|gran|s[oó]lida|r[eé]cord de|(?:sube|crece|aumenta|creci[oó]|aument[oó])(?: la)?)\s+demanda\b(?!\s+(?:contra|judicial|colectiva|penal|millonaria|por))")
_JUICIO = r"(?:lawsuits?|probes?|investigations?)"
_SALTO = r"(?:(?!(?:bids?|motions?|appeals?|efforts?|attempts?|requests?|parts?|some|most|much|one|from|after|on|as|amid|following|in|by|not|never|to|if|could|should|may|might|must|that|over|alleg\w*|claim\w*|says?|stocks?|shares?)\b)[\w$.,'’&-]+\s+)"
JUICIO_CERRADO = _r(r"(?<!\bto )\b(?:drops?|dropped|withdraws?|withdrew|dismiss(?:es|ed)|toss(?:es|ed)|throws? out|threw out|beats?|defeats?|defeated|wins? dismissal of|won dismissal of)\s+" + _SALTO + r"{0,5}?" + _JUICIO + r"\b|"
                    r"\b" + _JUICIO + r"\s+" + _SALTO + r"{0,6}?(?:dismissed|dropped|tossed|thrown out|withdrawn)\b|"
                    r"(?<!\bno )\b(?:rechazan?|rechaz[oó]|rechazaron|desestiman?|desestim[oó]|desestimaron|archivan?|archiv[oó]|retiran?|retir[oó]|anulan?|anul[oó])\s+(?:(?:la|las|una|el)\s+)?(?:demandas?|investigaci[oó]n)\b|"
                    r"\b(?:demanda|investigaci[oó]n)\s+(?:[\w.,'-]+\s+){0,5}?(?:desestimada|rechazada|archivada)\b")
# el juicio sigue vivo o alguien solo pide que se termine
_JUICIO_VIVO = _r(r"\b(?:reviv\w*|reinstat\w*|appeal\w*|refil\w*|overturn\w*|revers\w*|wants?|seeks?|asks?|urges?|hopes?|fails?|failed|refus\w*|los(?:es?|t)|bids?|motion|effort|"
                  r"den(?:y|ies|ied)|not|won[’']t|trying|tries|unfounded|new filing|refiling|out of (?:a |the )?[\w ]*lawsuit|apel\w*|reabr\w*|reabier\w*|revoc\w*|pide\w*|pidi[oó]|busca\w*)\b")


# consumo de luz: "demanda eléctrica récord" no es un juicio (si cae o presiona, sigue contando en contra)
CONSUMO = _r(r"\bdemanda (?:el[eé]ctrica|energ[eé]tica|r[eé]cord|del verano)\b|\bpicos? de demanda\b")
_CONSUMO_MAL = _r(r"\b(?:ca[ií]das?|cae|cay[oó]|bajas?|baj[oó]|menor|presi[oó]n|derrumb\w*|desplom\w*|retrocede|retrocedi[oó]|sin luz|sin servicio)\b")
_RECLAMO = _r(r"\b(?:marcha|protesta|reclam\w+|exig\w+|piden?|pedido|demand(?:s|ed|ing)? no)\b")  # "marcha por una navidad sin despidos": hay despidos


def _sin_negados(t: str) -> str:
    """El titular sin lo malo que se niega o ya se terminó."""
    if not _RECLAMO.search(t):
        t = NEGADO.sub(" ", t)
    if not _CONSUMO_MAL.search(t):
        t = CONSUMO.sub(" ", t)
    return t if _JUICIO_VIVO.search(t) else JUICIO_CERRADO.sub(" ", t)


def signo(t: str) -> tuple[int, str | None]:
    """(-1, 0, +1) de un titular y la palabra que lo decidió. Si trae algo bueno y algo malo, 0; un negocio frenado, -1;
    algo malo que se niega o ya se terminó, 0."""
    fr = FRENO.search(t)
    if fr:
        return -1, fr.group(0)
    neg, pos = NEGATIVO.search(t), POSITIVO.search(t)
    if not (neg or pos) or (neg and pos):
        return 0, None
    if neg:
        neg = NEGATIVO.search(_sin_negados(t))
        if not neg:
            return 0, None
    return (-1 if neg else 1), (neg or pos).group(0)


def url_google(q: str, idioma: str = "es") -> str:
    if idioma == "en":
        return f"https://news.google.com/rss/search?q={quote_plus(q)}+when:1d&hl=en-US&gl=US&ceid=US:en"
    return f"https://news.google.com/rss/search?q={quote_plus(q)}+when:1d&hl=es-419&gl=AR&ceid=AR:es-419"


def leer(horas: int = 12) -> list[dict]:
    from ..datos import gratis
    urls = FUENTES_RSS + [url_google(q, "en") for q in BUSQUEDAS_EN] + [url_google(q, "es") for q in BUSQUEDAS_ES]
    return gratis.noticias(urls, horas=horas, max_items=2000)


def _texto(n: dict) -> str:
    return f"{n.get('titulo', '')} {n.get('resumen', '')}"


def _grande(n: dict) -> bool:
    t = f"{n.get('fuente', '')} {n.get('titulo', '')}".lower()
    return any(f in t for f in FUENTES_GRANDES)


def detectar_temas(titulares: list[dict]) -> list[dict]:
    out = []
    for clave, nombre, patrones, efectos, fuerza, explica in TEMAS:
        hits = [n for n in titulares if all(p.search(n.get("titulo") or "") for p in patrones)]  # solo el título: el resumen mete ruido
        if not hits:
            continue
        unicos = list({n["titulo"][:70].lower(): n for n in hits}.values())
        if len(unicos) < 2 and not any(_grande(n) for n in unicos):
            continue
        out.append({"tema": clave, "nombre": nombre, "explica": explica, "efectos": efectos, "n": len(unicos),
                    "fuerza": round(min(fuerza + 0.15, fuerza + 0.02 * (len(unicos) - 2)), 2),
                    "titulares": [{"titulo": n["titulo"], "link": n.get("link"), "fuente": n.get("fuente")} for n in unicos[:5]]})
    # si hay tensión en el Golfo, "sube el petróleo" queda incluido; "baja" y "sube" a la vez se anulan
    claves = {t["tema"] for t in out}
    if {"petroleo_sube", "petroleo_baja"} <= claves:
        a, b = (next(t for t in out if t["tema"] == k) for k in ("petroleo_sube", "petroleo_baja"))
        out = [t for t in out if t["tema"] != ("petroleo_baja" if a["n"] >= b["n"] else "petroleo_sube")]
    if "tension_golfo" in claves:
        out = [t for t in out if t["tema"] != "petroleo_sube"]
    out += detectar_paises(titulares)  # cualquier país, aunque no tenga un tema armado
    return sorted(out, key=lambda t: -t["n"])


# ---------- sacudones en cualquier país (sin tener que armar un tema a mano) ----------
# Cada país: cómo se lo nombra en los titulares, qué papeles de acá dependen de él, si contagia a la Argentina
# (vecinos y socios: suben el riesgo país y bajan los bonos) y cuántos titulares hacen falta (los países que
# están siempre en las noticias, como EE.UU. o China, necesitan más para que sea un sacudón y no ruido de fondo).
PAISES = {
    "br": ("Brasil", r"brasil|brazil|bovespa|ibovespa|real brasile|brazilian real|\blula\b|bolsonaro|petrobras|planalto", BRASIL + ["TXAR", "ALUA"], True, 4),
    "cl": ("Chile", r"\bchile\b|chilen|chilean|peso chileno|\bipsa\b|santiago de chile|\bsqm\b", ["SQM", "ECH"], True, 4),
    "mx": ("México", r"m[eé]xico|mexican|mexicano|peso mexicano|sheinbaum|banxico", ["EWW", "AMX", "FMX", "KOF", "TV", "BSMX"], True, 4),
    "co": ("Colombia", r"colombia|colombian|peso colombiano|petro\b", ["EC", "CIB"], True, 4),
    "pe": ("Perú", r"\bper[uú]\b|peruan|peruvian|\blima\b", ["SCCO", "BAP", "BVN"], True, 4),
    "uy": ("Uruguay", r"uruguay", [], True, 4),
    "py": ("Paraguay", r"paraguay", [], True, 4),
    "bo": ("Bolivia", r"bolivia", [], True, 4),
    "ec": ("Ecuador", r"ecuador", [], True, 4),
    "ve": ("Venezuela", r"venezuel|maduro|pdvsa", ["XOM", "CVX"], True, 4),
    "us": ("EE.UU.", r"estados unidos|ee\.?\s?uu|\bu\.?s\.? (stocks|markets|economy)|wall street|trump|white house|casa blanca|treasur", INDICES, False, 12),
    "cn": ("China", r"\bchina\b|chin[ao]s?\b|chinese|beijing|pek[ií]n|shanghai|hong kong|\byuan\b|xi jinping", ["FXI", "BABA", "BIDU", "JD", "PDD", "NIO", "TCEHY", "VALE"], False, 10),
    "jp": ("Japón", r"jap[oó]n|japan|japanese|japon[eé]s|nikkei|\byen\b|tokio|tokyo", ["EWJ", "TM", "SONY", "HMC", "MUFG"], False, 6),
    "eu": ("Europa", r"europa|europe|eurozona|eurozone|\bbce\b|\becb\b|\beuro\b|alemania|germany|francia|france|italia|italy|espa[nñ]a|spain|\bdax\b|\bcac\b", ["EWG", "VGK", "SAP", "ASML", "NVO"], False, 8),
    "uk": ("Reino Unido", r"reino unido|\buk\b|britain|british|brit[aá]nic|londres|london|libra esterlina|\bpound\b|sterling|ftse", ["EWU", "BP", "SHEL", "HSBC", "GSK", "AZN"], False, 6),
    "in": ("India", r"\bindia\b|indian|\bindio\b|rupee|rupia\b|sensex|nifty|modi", ["INDA", "IBN", "HDB", "INFY", "WIT"], False, 5),
    "tw": ("Taiwán", r"taiw[aá]n|taiwanese|taipei", ["TSM", "UMC", "ASX"], False, 4),
    "kr": ("Corea del Sur", r"corea del sur|south korea|surcorean|korean won|kospi|se[uú]l|seoul", ["EWY", "KB", "PKX"], False, 4),
    "tr": ("Turquía", r"turqu[ií]a|turkey|t[uü]rkiye|turkish|lira turca|erdogan", ["TUR"], False, 4),
    "ru": ("Rusia", r"rusia|russia|kremlin|kreml|putin|moscow|mosc[uú]|ruble|rublo", PETROLEO + ORO, False, 6),
    "ua": ("Ucrania", r"ucrania|ukrain|kiev|kyiv|zelensk", ["ADM", "BG"] + DEFENSA, False, 6),
    "za": ("Sudáfrica", r"sud[aá]frica|south africa|\brand\b|johannesburg", ["EZA", "GFI", "HMY", "SBSW"], False, 4),
    "ca": ("Canadá", r"canad[aá]|canadian|ottawa|toronto", ["EWC", "SHOP", "CNQ", "SU", "ENB", "RY", "TD", "BNS"], False, 6),
}
SACUDON_MAL = _r(r"desplom|derrumb|se hunde|hunde|colaps|p[aá]nico|crisis|default|impago|cesaci[oó]n de pagos|devalu|golpe de estado|\bcoup\b|"
                 r"estado de sitio|protestas|disturbios|huelga general|terremoto|earthquake|tsunami|sanci[oó]n|sanction|plunge|crash|slump|tumble|"
                 r"sell-?off|turmoil|unrest|downgrade|rebaja (de )?(la )?calificaci|recesi[oó]n|recession|bancarrota|bankrupt|corralito|"
                 r"capital controls|control de cambios|guerra|invasi[oó]n|invade|fuga de capitales|capital flight|mínimo hist|record low|"
                 r"se dispara el d[oó]lar|cae (la|el) |caen (las|los) |sinks?\b|slides?\b|tanks?\b")
SACUDON_BIEN = _r(r"\brally|r[eé]cord(?!\s+(low|bajo|m[ií]nimo|ca[ií]da|drop|loss))|repunt|rebot|surge|soar|upgrade|mejora (de )?(la )?calificaci|acuerdo comercial|trade deal|"
                  r"est[ií]mulo|stimulus|alto el fuego|ceasefire|acuerdo de paz|peace deal|se recupera|recover")
MIN_SACUDON_LIMITE = 3  # un país vecino con 3 titulares duros ya es noticia


def detectar_paises(titulares: list[dict]) -> list[dict]:
    """Un país 'sacudido': muchos titulares de ese país con palabras de crisis (o de alivio) a la vez."""
    out = []
    for cod, (nombre, patron, papeles, contagia, minimo) in PAISES.items():
        rx = _r(patron)
        malos, buenos = [], []
        for n in titulares:
            t = re.sub(r"\s+[-–|]\s+[^-–|]{2,45}$", "", n.get("titulo") or "")  # sin el " - Nikkei Asia" del final (es la fuente)
            if not rx.search(t):
                continue
            m, b = SACUDON_MAL.search(t), SACUDON_BIEN.search(t)
            if m and not b:
                malos.append(n)
            elif b and not m:
                buenos.append(n)
        for lado, hits, d in (("crisis", malos, -1), ("alivio", buenos, 1)):
            unicos = list({n["titulo"][:70].lower(): n for n in hits}.values())
            if len(unicos) < minimo:
                continue
            efectos = {t: d for t in papeles}
            if contagia:  # vecino o socio: mueve el riesgo país y los bonos argentinos
                efectos.update({"AL30": d, "GD30": d})
            if cod == "us":
                efectos.update({t: d for t in EMERGENTES})
            expl = (f"Sacudón en {nombre}: " + ("muchas noticias de crisis a la vez (caída de la bolsa o la moneda, conflicto, default, elecciones con mala reacción...)."
                                               if d < 0 else "muchas noticias de alivio a la vez (rebote, acuerdo, mejora).")
                    + (f" Pega en los papeles ligados a {nombre}" + (" y, por contagio, en los bonos argentinos." if contagia else ".") if efectos else ""))
            out.append({"tema": f"pais_{cod}_{lado}", "nombre": f"{nombre}: {'sacudón' if d < 0 else 'alivio'}", "explica": expl,
                        "efectos": efectos, "n": len(unicos), "fuerza": round(min(0.5, 0.3 + 0.02 * (len(unicos) - minimo)), 2),
                        "titulares": [{"titulo": n["titulo"], "link": n.get("link"), "fuente": n.get("fuente")} for n in unicos[:5]]})
    return out


def claves_empresas(emisores: dict) -> dict[str, list[str]]:
    out = {tk: list(v) for tk, v in EMPRESAS_CEDEAR.items()}
    for tk, e in (emisores or {}).items():
        if e.get("sector") == "soberanos":
            continue
        cl = [x for x in {e.get("clave"), e.get("nombre")} if x and len(x) >= 4]
        if cl:
            out.setdefault(tk, []).extend(c.lower() for c in cl)
    return out


def detectar_empresas(titulares: list[dict], claves: dict[str, list[str]]) -> list[dict]:
    out: dict[str, dict] = {}
    for n in titulares:
        t = n.get("titulo") or ""
        tl = f" {t.lower()} "
        d, motivo = signo(t)
        if not d:
            continue
        for tk, cl in claves.items():
            if any(re.search(rf"(?<![\w]){re.escape(c)}(?![\w])", tl) for c in cl):
                rumor = bool(RUMOR.search(t))
                e = out.setdefault(tk, {"ticker": tk, "dir": 0, "rumor": rumor, "titulares": []})
                e["dir"] += d
                e["rumor"] = e["rumor"] and rumor
                e["titulares"].append({"titulo": t, "link": n.get("link"), "fuente": n.get("fuente"), "dir": d,
                                       "motivo": motivo})
    return [e for e in out.values() if e["dir"] != 0]


def marcar_novedad(temas: list[dict], conteos: dict, fecha: str) -> dict:
    """Un tema que aparece todos los días (ruido de fondo) no es noticia: lo que mueve precios es el cambio.
    Se compara la cantidad de titulares de hoy con el promedio de los días anteriores."""
    for t in temas:
        previos = [n for f, n in sorted((conteos.get(t["tema"]) or {}).items()) if f < fecha][-10:]
        base = sum(previos) / len(previos) if previos else 0
        t["base"] = round(base, 1)
        t["nuevo"] = (not previos and t["n"] >= 2) or (base > 0 and t["n"] >= 1.5 * base) or (len(previos) < 10 and base == 0)
        h = conteos.setdefault(t["tema"], {})
        h[fecha] = max(h.get(fecha, 0), t["n"])
    for k in list(conteos):
        conteos[k] = dict(sorted(conteos[k].items())[-20:])
    return conteos


def factor_tema(stats: dict, tema: str) -> float:
    """Aprende de lo que ya pasó: con 10 casos o más, si el tema no anticipó bien el precio pesa menos (o se silencia)."""
    s = (stats or {}).get(tema) or {}
    if s.get("casos", 0) < 10:
        return 1.0
    hit, ret = s["aciertos"] / s["casos"], s["suma_ret"] / s["casos"]
    if hit < 0.45 or ret < 0:
        return 0.0 if hit < 0.4 else 0.5
    return 1.3 if hit >= 0.55 and ret >= 0.5 else 1.0


# temas nuevos que se anotan y se miden pero no votan hasta probarse (10 casos o más y factor_tema > 0)
OBSERVACION = {"miedo_mercado"}


def senales(temas: list[dict], empresas: list[dict], existe, stats: dict | None = None) -> list[Senal]:
    out = []
    for t in temas:
        f = factor_tema(stats, t["tema"])
        if f == 0 or t.get("nuevo") is False:  # tema de fondo que se repite todos los días: no es noticia
            continue
        obs = t["tema"] in OBSERVACION and ((stats or {}).get(t["tema"]) or {}).get("casos", 0) < 10
        tit = t["titulares"][0]["titulo"]
        for tk, d in t["efectos"].items():
            if existe(tk):
                out.append(Senal("mundo", tk, d, 0.0 if obs else round(min(0.8, t["fuerza"] * f), 2),
                                 f"{t['nombre']} ({t['n']} titulares, ej.: «{tit[:110]}»). {t['explica']}" + (" (en observación: se mide, todavía no vota)" if obs else ""),
                                 {"tema": t["tema"], "titulares": t["titulares"][:3]}))
    for e in empresas:
        if not existe(e["ticker"]):
            continue
        d = 1 if e["dir"] > 0 else -1
        f = factor_tema(stats, "empresa_rumor" if e["rumor"] else "empresa_hecho")
        if f == 0:
            continue
        base = 0.25 if e["rumor"] else 0.4
        ej = e["titulares"][0]
        out.append(Senal("mundo", e["ticker"], d, round(min(0.7, (base + 0.05 * (len(e["titulares"]) - 1)) * f), 2),
                         f"{'Rumor' if e['rumor'] else 'Noticia'} de la empresa: «{ej['titulo'][:140]}» ({ej['motivo']}).",
                         {"tema": "empresa_rumor" if e["rumor"] else "empresa_hecho", "titulares": e["titulares"][:3]}))
    # una señal por ticker: si dos temas chocan, se suman
    por: dict[str, Senal] = {}
    for s in out:
        p = por.get(s.ticker)
        if not p:
            por[s.ticker] = s
            continue
        neto = p.direccion * p.fuerza + s.direccion * s.fuerza
        if abs(neto) < 0.1:
            por.pop(s.ticker)
            continue
        por[s.ticker] = Senal("mundo", s.ticker, 1 if neto > 0 else -1, round(min(0.8, abs(neto)), 2), p.texto + " " + s.texto,
                              {"tema": p.datos.get("tema"), "temas": [p.datos.get("tema"), s.datos.get("tema")],
                               "titulares": (p.datos.get("titulares") or [])[:2] + (s.datos.get("titulares") or [])[:1]})
    return list(por.values())


def alertas_radar(temas: list[dict], empresas: list[dict], existe) -> list[dict]:
    out = []
    for t in temas:
        if t["n"] >= 3 and t.get("nuevo") is not False:
            sube = [tk for tk, d in t["efectos"].items() if d > 0 and existe(tk)][:6]
            baja = [tk for tk, d in t["efectos"].items() if d < 0 and existe(tk)][:4]
            out.append({"tipo": "mundo", "tipos": ["mundo"], "ticker": t["nombre"].upper()[:40], "grupo": "macro", "valor": t["n"],
                        "severidad": "alta" if t["n"] >= 6 else "media",
                        "texto": f"🌍 {t['nombre']} ({t['n']} titulares). {t['explica']}"
                                 + (f" A favor: {', '.join(sube)}." if sube else "") + (f" En contra: {', '.join(baja)}." if baja else "")})
    for e in empresas:
        if existe(e["ticker"]) and not e["rumor"] and abs(e["dir"]) >= 1:
            out.append({"tipo": "mundo", "tipos": ["mundo"], "ticker": e["ticker"], "grupo": "acciones", "valor": e["dir"], "severidad": "media",
                        "texto": f"📰 {e['ticker']}: «{e['titulares'][0]['titulo'][:140]}»."})
    return out


# ---------- estadística propia por tema (aprende sola) ----------
def anotar(log: list[dict], sens: list[Senal], precio, fecha: str) -> bool:
    """Una anotación por tema, ticker y día, con el precio del momento. Devuelve si agregó algo."""
    ya = {(x["fecha"], x["tema"], x["ticker"]) for x in log}
    nuevo = False
    for s in sens:
        for tema in s.datos.get("temas") or [s.datos.get("tema")]:
            p = precio(s.ticker)
            if tema and p and (fecha, tema, s.ticker) not in ya:
                log.append({"fecha": fecha, "tema": tema, "ticker": s.ticker, "dir": s.direccion, "precio": p})
                ya.add((fecha, tema, s.ticker))
                nuevo = True
    return nuevo


def evaluar(log: list[dict], stats: dict, precio, hoy: str, dias: int = 7) -> tuple[list[dict], dict]:
    """Las anotaciones de hace 7 días corridos (~5 ruedas) se cierran: ¿el precio fue para donde dijo el tema?"""
    from datetime import date
    from ..nucleo.calibracion import _sumar
    quedan = []
    for x in log:
        if (date.fromisoformat(hoy) - date.fromisoformat(x["fecha"])).days < dias:
            quedan.append(x)
            continue
        p = precio(x["ticker"])
        if p and x.get("precio"):
            _sumar(stats.setdefault(x["tema"], {}), (p / x["precio"] - 1) * 100 * x["dir"], 0.5)
    return quedan, stats


# ---------- noticias de un papel puntual (para el debate) ----------
def nombre_yahoo(simbolo_us: str) -> str | None:
    """Nombre de la empresa en Yahoo (gratis), para buscar sus noticias. Ej.: IREN -> 'IREN Limited'."""
    from ..datos.gratis import _S, _UA_JSON
    try:
        r = _S.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": simbolo_us, "quotesCount": 3, "newsCount": 0},
                   headers=_UA_JSON, timeout=15).json()
        for q in r.get("quotes") or []:
            if (q.get("symbol") or "").upper() == simbolo_us.upper():
                return q.get("longname") or q.get("shortname")
    except Exception as ex:
        print(f"[mundo] nombre {simbolo_us}: {ex}")
    return None


def _limpiar_nombre(n: str) -> str:
    return re.sub(r",?\s+(inc\.?|corp(oration)?\.?|ltd\.?|limited|plc|s\.a\.?|holdings?|co\.?|group|n\.v\.?|class [a-c])\b.*$", "", n, flags=re.I).strip() or n


_BASURA = re.compile(r"\b(call|put)\s*\(|\b[A-Z]{1,5}\d{6}[CP]\d{5,}\b|cotizaci[oó]n e historial|stock price, news, quote|historical prices|option chain", re.I)


def titular_valido(titulo: str, clave: str, ticker: str) -> bool:
    """02/11: el titular tiene que ser DE la empresa. Antes 'DOME' tomaba 'Pioneer Dome' (una mina australiana) y VXX una
    página de opciones de Yahoo. Ahora: nombre como palabra entera, o el ticker en mayúsculas como palabra; sin páginas de
    cotización u opciones."""
    if _BASURA.search(titulo):
        return False
    nombre_ok = bool(clave) and len(clave) >= 4 and re.search(rf"(?<![\w]){re.escape(clave)}(?![\w])", titulo.lower())
    ticker_ok = re.search(rf"(?<![\w$]){re.escape(ticker.upper())}(?![\w])|\${re.escape(ticker.upper())}\b", titulo) is not None
    return bool(nombre_ok or ticker_ok)


def noticias_papel(ticker: str, nombre: str | None, local: bool) -> dict:
    """Busca titulares de los últimos 3 días del papel y los clasifica (buenos / malos / sin impacto claro)."""
    from ..datos import gratis
    base = _limpiar_nombre(nombre) if nombre else ticker
    if local:
        urls = [url_google(f'"{base}"', "es").replace("when:1d", "when:3d")]
    else:
        urls = [url_google(f'"{base}" OR "{ticker} stock"', "en").replace("when:1d", "when:3d"),
                url_google(f'"{base}"', "es").replace("when:1d", "when:3d")]
    tit = gratis.noticias(urls, horas=72, max_items=25)
    clave = base.lower().split()[0] if base else ticker.lower()
    tit = [n for n in tit if titular_valido(n["titulo"], clave, ticker)]
    clas = []
    for n in tit[:12]:
        t = n["titulo"]
        d, motivo = signo(t)
        clas.append({"titulo": t, "link": n.get("link"), "fuente": n.get("fuente"), "fecha": n.get("fecha"), "dir": d,
                     "rumor": bool(RUMOR.search(t)), "motivo": motivo})
    return {"nombre": base, "titulares": clas}


def senal_papel(ticker: str, info: dict, stats: dict | None = None) -> Senal:
    tits = info.get("titulares") or []
    con = [t for t in tits if t["dir"]]
    neto = sum(t["dir"] * (0.5 if t["rumor"] else 1) for t in con)
    nombre = info.get("nombre") or ticker
    if not tits:
        return Senal("mundo", ticker, 0, 0.0, f"Busqué noticias de {nombre} de los últimos 3 días: no encontré nada. Sin novedades que muevan el precio.",
                     {"tema": "papel", "titulares": []}, evaluable=False)
    if abs(neto) < 1:
        ej = "; ".join(f"«{t['titulo'][:90]}»" for t in tits[:2])
        return Senal("mundo", ticker, 0, 0.0, f"Noticias de {nombre} en los últimos 3 días ({len(tits)}), sin impacto claro: {ej}.",
                     {"tema": "papel", "titulares": tits[:4]}, evaluable=False)
    d = 1 if neto > 0 else -1
    principales = [t for t in con if t["dir"] == d]
    f = factor_tema(stats, "empresa_rumor" if all(t["rumor"] for t in principales) else "empresa_hecho") or 0.5
    fuerza = round(min(0.6, (0.25 + 0.08 * (abs(neto) - 1)) * f), 2)
    ej = principales[0]
    return Senal("mundo", ticker, d, fuerza,
                 f"Noticias de {nombre} ({len(tits)} en 3 días, {len(principales)} {'buenas' if d > 0 else 'malas'}): «{ej['titulo'][:130]}»"
                 + (" (rumor)" if ej["rumor"] else "") + ".",
                 {"tema": "empresa_rumor" if all(t["rumor"] for t in principales) else "empresa_hecho", "titulares": tits[:4]})
