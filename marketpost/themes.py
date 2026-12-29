"""The post themes: what each one tracks, how it talks, and when it posts."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Asset:
    symbol: str                 # Yahoo Finance symbol, e.g. "RY.TO", "BTC-USD"
    name: str                   # display name
    tag: str = ""               # hashtag, e.g. "#rbc"
    search: tuple = ()          # names headlines use, e.g. ("RBC", "Royal Bank")
    currency: str = ""          # "" = the theme's currency; "C$" for TSX listings
    sector: str = ""            # short sector label shown with the name, e.g. "Memory"

    @property
    def ticker(self) -> str:
        """Short ticker for display: RY.TO -> RY, BTC-USD -> BTC."""
        return self.symbol.split(".")[0].removesuffix("-USD")

    @property
    def hashtag(self) -> str:
        return self.tag or "#" + "".join(ch for ch in self.name.lower() if ch.isalnum())

    @property
    def news_names(self) -> tuple:
        return self.search or (self.name.split()[0],)


@dataclass(frozen=True)
class Theme:
    key: str
    label: str                  # on the image, e.g. "AI STOCKS"
    plural: str                 # in text, e.g. "AI stocks" ("as AI stocks rally", "4 of 5 AI stocks rise")
    adj: str                    # e.g. "AI-stock" ("biggest AI-stock moves")
    hour: int                   # local (Toronto) hour to post, 24 h clock
    currency: str               # "$" or "C$"
    hashtags: str
    assets: tuple
    feeds: tuple                # (source name, RSS url)
    topic_words: dict = field(default_factory=dict)
    scale: float = 1.0          # typical move size: crypto moves more, banks less
    crypto: bool = False        # trades 24/7: always a 24-hour post, no weekend recaps
    window: tuple = ()          # (start, end) in minutes after midnight; default: hour .. hour+3
    weekdays_only: bool = False
    repeatable: bool = False    # may post several times a day (breaking news)
    max_per_day: int = 1
    days: tuple = ()            # weekdays it posts on (Monday = 0); empty = every day

    @property
    def window_minutes(self) -> tuple:
        return self.window or (self.hour * 60, (self.hour + 3) * 60)


def _s(sector: str, *assets: tuple) -> tuple:
    """Assets of one sector: (symbol, name, hashtag, names headlines use)."""
    return tuple(Asset(sym, name, tag, search, "", sector) for sym, name, tag, search in assets)


# "AI stocks" = the whole AI build-out: platforms, data centers, chips, networking, memory,
# robotics, cybersecurity, AI software, space & defense, and the nuclear power behind it.
AI_ASSETS = (
    _s("AI", ("NVDA", "NVIDIA", "#nvidia", ("Nvidia",)), ("MSFT", "Microsoft", "#microsoft", ()),
       ("GOOGL", "Alphabet", "#google", ("Alphabet", "Google")), ("META", "Meta Platforms", "#meta", ("Meta",)),
       ("AMZN", "Amazon", "#amazon", ()), ("ANT", "Anthropic", "#anthropic", ()))
    + _s("Data center", ("NBIS", "Nebius", "#nebius", ()), ("CRWV", "CoreWeave", "#coreweave", ()),
         ("VRT", "Vertiv", "#vertiv", ()), ("EQIX", "Equinix", "#equinix", ()),
         ("DLR", "Digital Realty", "#digitalrealty", ()), ("SMCI", "Super Micro", "#supermicro", ("Super Micro", "Supermicro")),
         ("DELL", "Dell", "#dell", ()))
    + _s("Semis", ("AMD", "AMD", "#amd", ()), ("AVGO", "Broadcom", "#broadcom", ()),
         ("TSM", "TSMC", "#tsmc", ("TSMC", "Taiwan Semiconductor")), ("ARM", "Arm Holdings", "#armholdings", ("Arm",)),
         ("INTC", "Intel", "#intel", ()), ("QCOM", "Qualcomm", "#qualcomm", ()), ("ASML", "ASML", "#asml", ()),
         ("AMAT", "Applied Materials", "#appliedmaterials", ()), ("LRCX", "Lam Research", "#lamresearch", ()))
    + _s("Networking", ("ANET", "Arista", "#arista", ("Arista",)), ("CSCO", "Cisco", "#cisco", ()),
         ("MRVL", "Marvell", "#marvell", ()), ("CRDO", "Credo", "#credo", ("Credo",)), ("CIEN", "Ciena", "#ciena", ()),
         ("COHR", "Coherent", "#coherent", ()))
    + _s("Memory", ("MU", "Micron", "#micron", ()), ("WDC", "Western Digital", "#westerndigital", ()),
         ("STX", "Seagate", "#seagate", ()), ("SNDK", "SanDisk", "#sandisk", ("SanDisk", "Sandisk")))
    + _s("Robotics", ("TSLA", "Tesla", "#tesla", ()), ("ISRG", "Intuitive Surgical", "#intuitivesurgical", ("Intuitive",)),
         ("SYM", "Symbotic", "#symbotic", ()), ("TER", "Teradyne", "#teradyne", ()),
         ("ROK", "Rockwell Automation", "#rockwell", ("Rockwell",)))
    + _s("Cyber", ("CRWD", "CrowdStrike", "#crowdstrike", ()), ("PANW", "Palo Alto Networks", "#paloaltonetworks", ("Palo Alto",)),
         ("ZS", "Zscaler", "#zscaler", ()), ("FTNT", "Fortinet", "#fortinet", ()), ("NET", "Cloudflare", "#cloudflare", ()),
         ("S", "SentinelOne", "#sentinelone", ()))
    + _s("AI software", ("PLTR", "Palantir", "#palantir", ()), ("ORCL", "Oracle", "#oracle", ()),
         ("CRM", "Salesforce", "#salesforce", ()), ("NOW", "ServiceNow", "#servicenow", ()),
         ("SNOW", "Snowflake", "#snowflake", ()), ("PATH", "UiPath", "#uipath", ()))
    + _s("Space & defense", ("LMT", "Lockheed Martin", "#lockheedmartin", ("Lockheed",)), ("RTX", "RTX", "#rtx", ("RTX", "Raytheon")),
         ("NOC", "Northrop Grumman", "#northropgrumman", ("Northrop",)), ("GD", "General Dynamics", "#generaldynamics", ()),
         ("RKLB", "Rocket Lab", "#rocketlab", ()), ("ASTS", "AST SpaceMobile", "#astspacemobile", ()))
    + _s("Nuclear", ("CEG", "Constellation Energy", "#constellationenergy", ("Constellation",)), ("VST", "Vistra", "#vistra", ()),
         ("OKLO", "Oklo", "#oklo", ()), ("SMR", "NuScale", "#nuscale", ()), ("CCJ", "Cameco", "#cameco", ()),
         ("BWXT", "BWX Technologies", "#bwxt", ("BWX",)), ("LEU", "Centrus Energy", "#centrus", ("Centrus",)))
)

AI = Theme(
    key="ai", label="AI Stocks", plural="AI stocks", adj="AI-stock", hour=17, currency="$",
    hashtags="#AIstocks #stockmarket",
    assets=AI_ASSETS,
    feeds=(
        ("CNBC", "https://www.cnbc.com/id/19854910/device/rss/rss.html"),
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSWSJD"),
        ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
        ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/"),
        ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ),
    topic_words={
        "ai": 3, "artificial intelligence": 4, "openai": 3, "chatgpt": 2, "agents": 2, "chip": 3, "chips": 3,
        "chipmaker": 3, "semiconductor": 3, "semiconductors": 3, "data center": 3, "data centers": 3,
        "gpu": 3, "nasdaq": 2, "tech stocks": 4, "memory": 2, "storage": 1, "hbm": 3, "networking": 2,
        "robot": 3, "robots": 3, "robotics": 3, "humanoid": 3, "cybersecurity": 3, "cyberattack": 3, "hack": 2,
        "defense": 2, "pentagon": 2, "space": 2, "satellite": 2, "rocket": 2, "nuclear": 3, "uranium": 3,
        "reactor": 3, "power demand": 3, "export controls": 3,
    },
)

US_BANKS = Theme(
    key="usbanks", label="US Banks", plural="US bank stocks", adj="US-bank", hour=18, currency="$",
    hashtags="#bankstocks #wallstreet #stockmarket",
    assets=(
        Asset("JPM", "JPMorgan Chase", "#jpmorgan", ("JPMorgan", "JPMorgan Chase", "Jamie Dimon")),
        Asset("BAC", "Bank of America", "#bankofamerica", ("Bank of America", "BofA")),
        Asset("WFC", "Wells Fargo", "#wellsfargo", ("Wells Fargo",)),
        Asset("C", "Citigroup", "#citi", ("Citigroup", "Citi")),
        Asset("GS", "Goldman Sachs", "#goldmansachs", ("Goldman Sachs", "Goldman")),
        Asset("MS", "Morgan Stanley", "#morganstanley", ("Morgan Stanley",)),
        Asset("USB", "U.S. Bancorp", "#usbank", ("U.S. Bancorp", "U.S. Bank")),
        Asset("PNC", "PNC Financial", "#pnc", ("PNC",)),
    ),
    feeds=(
        ("CNBC", "https://www.cnbc.com/id/10000664/device/rss/rss.html"),
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
    ),
    topic_words={
        "bank": 3, "banks": 3, "banking": 3, "lender": 2, "lenders": 2, "fed": 2, "federal reserve": 3,
        "interest rates": 2, "rates": 1, "credit": 1, "loans": 2, "deposits": 2, "wall street": 2,
        "financials": 3, "stress test": 3,
    },
    scale=0.75,
)

CA_BANKS = Theme(
    key="cabanks", label="Canadian Banks", plural="Canadian bank stocks", adj="Canadian-bank", hour=19,
    currency="C$", hashtags="#canadianbanks #TSX #baystreet",
    assets=(
        Asset("RY.TO", "RBC", "#rbc", ("RBC", "Royal Bank"), "C$"),
        Asset("TD.TO", "TD Bank", "#tdbank", ("TD", "TD Bank", "Toronto-Dominion"), "C$"),
        Asset("BNS.TO", "Scotiabank", "#scotiabank", ("Scotiabank", "Bank of Nova Scotia"), "C$"),
        Asset("BMO.TO", "BMO", "#bmo", ("BMO", "Bank of Montreal"), "C$"),
        Asset("CM.TO", "CIBC", "#cibc", ("CIBC",), "C$"),
        Asset("NA.TO", "National Bank", "#nationalbank", ("National Bank",), "C$"),
    ),
    feeds=(
        ("The Globe and Mail", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/"),
        ("Financial Post", "https://financialpost.com/feed"),
        ("CBC News", "https://www.cbc.ca/webfeed/rss/rss-business"),
    ),
    topic_words={
        "bank": 3, "banks": 3, "banking": 3, "big six": 4, "lender": 2, "lenders": 2,
        "bank of canada": 3, "interest rates": 2, "rates": 1, "mortgage": 2, "mortgages": 2,
        "tsx": 3, "bay street": 3, "osfi": 3,
    },
    scale=0.75,
)

CRYPTO = Theme(
    key="crypto", label="Crypto", plural="cryptos", adj="crypto", hour=20, currency="$",
    hashtags="#crypto #cryptonews",
    assets=(
        Asset("BTC-USD", "Bitcoin", "#bitcoin", ("Bitcoin", "BTC")),
        Asset("ETH-USD", "Ethereum", "#ethereum", ("Ethereum", "Ether", "ETH")),
        Asset("XRP-USD", "XRP", "#xrp", ("XRP", "Ripple")),
        Asset("BNB-USD", "BNB", "#bnb", ("BNB", "Binance")),
        Asset("SOL-USD", "Solana", "#solana", ("Solana", "SOL")),
        Asset("DOGE-USD", "Dogecoin", "#dogecoin", ("Dogecoin", "DOGE")),
        Asset("ADA-USD", "Cardano", "#cardano", ("Cardano",)),
        Asset("TRX-USD", "TRON", "#tron", ("TRON",)),
        Asset("AVAX-USD", "Avalanche", "#avalanche", ("Avalanche", "AVAX")),
        Asset("LINK-USD", "Chainlink", "#chainlink", ("Chainlink",)),
        Asset("DOT-USD", "Polkadot", "#polkadot", ("Polkadot",)),
        Asset("LTC-USD", "Litecoin", "#litecoin", ("Litecoin",)),
    ),
    feeds=(
        ("Cointelegraph", "https://cointelegraph.com/rss"),
        ("Decrypt", "https://decrypt.co/feed"),
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ),
    topic_words={
        "crypto": 3, "cryptocurrency": 3, "bitcoin": 3, "ethereum": 3, "token": 2, "tokens": 2,
        "etf": 2, "stablecoin": 2, "blockchain": 2, "sec": 1, "coinbase": 2, "binance": 2,
    },
    scale=1.5,
    crypto=True,
)

BANKS = Theme(
    key="banks", label="Banks", plural="bank stocks", adj="bank", hour=18, currency="$",
    hashtags="#bankstocks #stockmarket",
    assets=US_BANKS.assets + CA_BANKS.assets,   # US banks in $, Canada's Big Six in C$
    feeds=US_BANKS.feeds + CA_BANKS.feeds,
    topic_words={**US_BANKS.topic_words, **CA_BANKS.topic_words},
    scale=0.75,
)

MORNING = Theme(
    key="morning", label="Morning Brief", plural="stocks", adj="pre-market", hour=8, currency="$",
    hashtags="#premarket #stockmarket",
    # Pre-market movers come from the AI stocks, US banks and the Canadian banks' New York listings.
    assets=AI.assets + US_BANKS.assets + (
        Asset("RY", "RBC", "#rbc", ("RBC", "Royal Bank")),
        Asset("TD", "TD Bank", "#tdbank", ("TD", "TD Bank", "Toronto-Dominion")),
        Asset("BNS", "Scotiabank", "#scotiabank", ("Scotiabank", "Bank of Nova Scotia")),
        Asset("BMO", "BMO", "#bmo", ("BMO", "Bank of Montreal")),
        Asset("CM", "CIBC", "#cibc", ("CIBC",)),
    ),
    feeds=(
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
        ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
        ("The Globe and Mail", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/"),
    ),
    topic_words={
        "futures": 4, "premarket": 4, "pre-market": 4, "s&p": 3, "s&p 500": 4, "nasdaq": 3, "dow": 3,
        "stock market": 4, "wall street": 3, "fed": 2, "inflation": 3, "jobs report": 4, "cpi": 3,
        "treasury": 2, "yields": 2, "oil": 1, "tsx": 2, "earnings": 2, "ai": 2, "bitcoin": 2,
    },
    window=(8 * 60 + 45, 9 * 60 + 25),  # 8:45-9:25 am, so it is out before the 9:30 open
    weekdays_only=True,
)

BREAKING = Theme(
    key="breaking", label="Breaking", plural="stocks", adj="breaking", hour=9, currency="$",
    hashtags="#breakingnews #stockmarket", assets=(), feeds=(),
    # Checked on every run, 8 am-8 pm Toronto: macro news (Fed, Bank of Canada, tariffs) any
    # time in that window; big stock moves only during market hours (9:45 am-4:30 pm).
    window=(8 * 60, 20 * 60),
    repeatable=True, max_per_day=3,
)

BURRY = Theme(
    key="burry", label="Burry Watch", plural="stocks", adj="Burry", hour=8, currency="$",
    hashtags="#michaelburry #bigshort", assets=(), feeds=(),
    window=(8 * 60, 20 * 60),   # checked on every run, 8 am-8 pm; at most one post a day
    repeatable=True, max_per_day=1,
)

MUSK = Theme(
    key="musk", label="Musk & Grok Watch", plural="stocks", adj="Musk", hour=8, currency="$",
    hashtags="#elonmusk #tesla", assets=(), feeds=(),
    window=(8 * 60, 20 * 60),   # checked on every run, 8 am-8 pm; at most one post a day
    repeatable=True, max_per_day=1,
)

TRUMP = Theme(
    key="trump", label="Trump Watch", plural="stocks", adj="Trump", hour=7, currency="$",
    hashtags="#trump #stockmarket", assets=(), feeds=(),
    window=(7 * 60, 22 * 60),   # checked on every run, 7 am-10 pm; at most 3 a day, 2 h apart
    repeatable=True, max_per_day=3,
)

EXPLAIN = Theme(
    key="explain", label="Explained", plural="stocks", adj="explained", hour=12, currency="$",
    hashtags="#explained #investing101", assets=(), feeds=(),
    window=(12 * 60, 15 * 60), days=(2, 6),   # Wednesday and Sunday, noon-3 pm
)

# Scheduled themes. US_BANKS and CA_BANKS stay defined (BANKS combines them).
THEMES = {t.key: t for t in (MORNING, AI, BANKS, CRYPTO, BREAKING, BURRY, MUSK, TRUMP, EXPLAIN)}


def assets(theme: Theme) -> list[Asset]:
    """WATCHLIST_<KEY> (or WATCHLIST for AI) can replace the list: 'NVDA,AMD' or 'NVDA:NVIDIA,AMD'."""
    raw = os.environ.get(f"WATCHLIST_{theme.key.upper()}", "").strip()
    if not raw and theme.key == "ai":
        raw = os.environ.get("WATCHLIST", "").strip()
    if not raw:
        return list(theme.assets)
    known = {a.symbol: a for a in theme.assets}
    out = []
    for part in raw.split(","):
        symbol, _, name = part.strip().partition(":")
        symbol = symbol.strip().upper()
        if not symbol:
            continue
        base = known.get(symbol)
        if base and not name:
            out.append(base)
        else:
            out.append(Asset(symbol, name.strip() or (base.name if base else symbol),
                             base.tag if base else "", base.search if base else ()))
    return out or list(theme.assets)


def hashtags(theme: Theme) -> str:
    """HASHTAGS_<KEY> (or HASHTAGS for AI) can replace the fixed tags."""
    raw = os.environ.get(f"HASHTAGS_{theme.key.upper()}", "").strip()
    if not raw and theme.key == "ai":
        raw = os.environ.get("HASHTAGS", "").strip()
    return raw or theme.hashtags
