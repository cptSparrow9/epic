"""Explained: a weekly carousel that teaches one idea behind the news (Wednesdays and Sundays).

Saves and shares are what Instagram rewards most, and a short, clear explainer is the kind
of post people save and send to a friend. The explainers are hand-written below (general,
factual, no advice) and rotate, one per posting day, so the same one returns only after the
whole list has run.

Outputs: slides/01.jpg.. (1080x1350), post.jpg (the cover, square), story.jpg, caption.txt, meta.json.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageDraw

from . import config
from .image import TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .reel import F, _background, _fit, _spaced, a
from .sectors import PAD, SH, SW, _header

START = date(2026, 12, 28)      # rotation starts here: the first post (Wed Dec 30) is the first explainer
DAYS = (2, 6)                   # Wednesday and Sunday (also in themes.EXPLAIN)


@dataclass
class Explainer:
    key: str
    title: str                  # the cover hook
    sub: str
    slides: tuple               # (heading, body)
    friend: str                 # "Send it to a friend who ..."
    hashtags: str


EXPLAINERS = (
    Explainer(
        "short", "How Michael Burry makes money when stocks fall", "Short selling, explained",
        (("What is a short?", "A short seller borrows shares, sells them now, and hopes to buy them back "
                              "cheaper later. The difference is the profit."),
         ("Puts: the other way", "Many big investors bet against a stock with put options instead: the right "
                                 "to sell at a set price. Burry's filings often show puts, not borrowed shares."),
         ("The risk", "A stock can only fall to $0, but it can rise without limit. That makes shorting riskier "
                      "than buying: the losses have no cap."),
         ("Short squeeze", "When a heavily shorted stock jumps, short sellers rush to buy shares back, which "
                           "can push the price even higher."),
         ("What it doesn't mean", "A famous short is one investor's bet, not a prediction that will come true. "
                                  "Shorts can be hedges, and positions change.")),
        "follows Michael Burry", "#shortselling #michaelburry"),
    Explainer(
        "13f", "What a 13F filing tells you, and what it doesn't", "How we read big investors' holdings",
        (("What is a 13F?", "Investment managers with over $100 million in U.S. stocks must report their "
                            "holdings to the SEC every quarter, on Form 13F."),
         ("It's late", "The filing is due 45 days after each quarter ends. By the time you read it, the fund "
                       "may already have sold."),
         ("It's incomplete", "A 13F lists long positions and options on U.S. stocks. It doesn't show short "
                             "sales of shares, cash, or most non-U.S. holdings."),
         ("Puts and calls", "Options are listed by the value of the shares behind them, which can make a "
                            "small bet look huge."),
         ("How to use it", "Treat it as a snapshot of the past, not a buy list. Every filing is free on "
                           "the SEC's EDGAR website.")),
        "copies hedge fund trades", "#13F #hedgefunds"),
    Explainer(
        "fed", "Why Fed rate decisions move tech stocks", "Interest rates, explained",
        (("What the Fed sets", "The Federal Reserve sets a target for the federal funds rate, what banks charge "
                               "each other overnight. It ripples into loans, mortgages and bonds."),
         ("Future profits shrink", "Investors value a company by its future profits. Higher rates make money "
                                   "promised years from now worth less today."),
         ("Why tech feels it most", "Many AI and tech companies are valued on profits expected far in the "
                                    "future, so rate changes hit them harder than steady businesses."),
         ("Expectations matter", "Markets price in what they expect. A cut everyone saw coming may barely move "
                                 "stocks; a surprise can move them a lot."),
         ("Watch the words", "The statement and the press conference hint at what comes next, and that "
                             "guidance often matters more than the decision itself.")),
        "keeps asking why stocks dropped", "#federalreserve #interestrates"),
    Explainer(
        "war", "Why oil and gold jump when conflict breaks out", "Markets and geopolitics, explained",
        (("Oil: supply fear", "If a conflict could disrupt oil production or shipping routes, traders bid "
                              "prices up before a single barrel is actually lost."),
         ("Gold: the safe haven", "In uncertain times many investors move money into gold, which has held "
                                  "value for centuries."),
         ("Stocks often dip first", "Uncertainty makes investors cautious, so broad indexes often fall on the "
                                    "first headlines. Defense stocks sometimes rise."),
         ("Not always", "Some days oil and gold fall even on war news, when traders expect the conflict to "
                        "stay small or end quickly."),
         ("Often short-lived", "In the past, markets have often recovered from geopolitical shocks within "
                               "weeks or months. Every situation is different.")),
        "watches the news all day", "#geopolitics #oil #gold"),
    Explainer(
        "premarket", "What pre-market trading and futures tell you", "Before the opening bell, explained",
        (("Pre-market", "U.S. stocks can trade before the 9:30 am ET open, from as early as 4 am, on "
                        "electronic networks."),
         ("Thin trading", "Fewer shares change hands, so prices can swing more and may not hold once the "
                          "market opens."),
         ("Futures", "S&P 500 and Nasdaq 100 futures trade nearly around the clock from Sunday evening to "
                     "Friday. They show where traders think the indexes are heading."),
         ("Why they move overnight", "Earnings released after the close, economic data, and news from Asia and "
                                     "Europe all move futures before New York wakes up."),
         ("A hint, not a promise", "A strong pre-market can fade by noon. Treat it as an early read, not "
                                   "the final word.")),
        "checks stocks before work", "#premarket #futures"),
    Explainer(
        "tariffs", "Tariffs, explained in 60 seconds", "Who pays, and why stocks react",
        (("What is a tariff?", "A tax on imported goods, paid to the government by the company that "
                               "imports them."),
         ("Who pays?", "The importer pays at the border. Part of the cost is often passed on to customers "
                       "through higher prices; how much varies."),
         ("Why stocks react", "Companies that rely on imported parts, like chips and electronics, can see "
                              "costs rise. Exporters can face tariffs abroad."),
         ("Retaliation", "Other countries often answer with tariffs of their own, which can hit farmers and "
                         "manufacturers."),
         ("Uncertainty", "The biggest market moves often come on the announcement, before anyone knows the "
                         "final details.")),
        "keeps hearing about tariffs", "#tariffs #trade"),
    Explainer(
        "marketcap", "Why a $50 stock can be bigger than a $500 one", "Market cap, explained",
        (("Price alone means little", "A share price says nothing about a company's size without the number "
                                      "of shares."),
         ("Market cap", "Share price × number of shares = market capitalization: the market's value of the "
                        "whole company."),
         ("Example", "$50 × 10 billion shares = $500 billion. $500 × 100 million shares = $50 billion. "
                     "The $50 stock is 10× bigger."),
         ("Stock splits", "A 10-for-1 split turns each share into 10, at a tenth of the price. The company's "
                          "value doesn't change."),
         ("Size buckets", "Roughly: mega cap over $200 billion, large cap $10-200 billion, mid cap $2-10 "
                          "billion, small cap under $2 billion.")),
        "thinks cheap stocks are bargains", "#marketcap #investing"),
    Explainer(
        "pe", "P/E ratio: is a stock expensive?", "The most-quoted number in investing",
        (("The formula", "P/E = share price ÷ earnings per share over the last 12 months."),
         ("What it means", "A P/E of 30 means investors pay $30 for every $1 of yearly profit."),
         ("High P/E", "Usually means investors expect fast growth, as with many AI stocks. It can also mean a "
                      "stock is priced for perfection."),
         ("Compare like with like", "P/E is most useful against similar companies or the stock's own history. "
                                    "A bank and a chipmaker normally have very different P/Es."),
         ("Forward P/E", "Uses next year's expected earnings instead. Those are estimates, and estimates can "
                         "be wrong.")),
        "is just getting into stocks", "#peratio #valuation"),
    Explainer(
        "earnings", "Why a stock can fall after great earnings", "Earnings season, explained",
        (("Expectations", "Analysts publish estimates before each report. Stocks react to results versus "
                          "those estimates, not versus last year."),
         ("The bar can be higher", "Sometimes the market expects even more than the official estimates, so "
                                   "a 'beat' still disappoints."),
         ("Guidance", "What the company says about the next quarter often matters more than the quarter it "
                      "just finished."),
         ("Priced in", "If a stock ran up before earnings, the good news may already be in the price."),
         ("When it moves", "Most companies report before the open or after the close, so the biggest move "
                           "often shows up after hours or pre-market.")),
        "lost money on a 'beat'", "#earnings #earningsseason"),
    Explainer(
        "etf", "ETFs: owning 500 companies in one trade", "Funds, explained",
        (("What is an ETF?", "An exchange-traded fund holds a basket of assets and trades like a single "
                             "stock."),
         ("Index ETFs", "Many track an index like the S&P 500 or Nasdaq 100, so one share gives you a slice "
                        "of every company in it."),
         ("Theme ETFs", "Others focus on one theme, like semiconductors, cybersecurity or nuclear energy."),
         ("Costs", "ETFs charge a yearly fee called the expense ratio. Broad index ETFs are often among the "
                   "cheapest."),
         ("Concentration", "Check the top holdings: some 'diversified' funds have a large share in just a "
                           "few giant companies.")),
        "wants to start investing", "#etf #indexfunds"),
)


def pick(day: date) -> Explainer:
    """The next explainer in the rotation: one per posting day since START."""
    from datetime import timedelta
    n = sum(1 for k in range(max((day - START).days, 0)) if (START + timedelta(k)).weekday() in DAYS)
    return EXPLAINERS[n % len(EXPLAINERS)]


def _wrap(d, text: str, font, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=font) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def _foot(d) -> None:
    d.text((PAD, SH - 92), "For education only · Not financial advice", font=F("Medium", 20), fill=a(TEXT_3, 1))
    if config.BRAND_HANDLE:
        hf = F("Bold", 22)
        d.text((SW - PAD - d.textlength(config.BRAND_HANDLE, font=hf), SH - 60), config.BRAND_HANDLE, font=hf,
               fill=a(TEXT_2, 1))


def cover(ex: Explainer) -> Image.Image:
    img = _background(VIOLET, SW, SH)
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, "EXPLAINED", f"{len(ex.slides)} SLIDES")
    for size in (96, 86, 76, 68):
        lines = _wrap(d, ex.title, F("Black", size), SW - 2 * PAD)
        if len(lines) <= 5:
            break
    y = 300
    for line in lines:
        d.text((PAD, y), line, font=F("Black", size), fill=a(TEXT, 1))
        y += int(size * 1.12)
    d.text((PAD, y + 30), ex.sub, font=F("SemiBold", 38), fill=a(VIOLET, 1))
    tag = "SAVE THIS FOR LATER"
    tf = F("Bold", 26)
    tw = sum(d.textlength(ch, font=tf) + 3 for ch in tag) - 3
    d.rounded_rectangle((PAD, SH - 270, PAD + tw + 56, SH - 214), radius=28, fill=a(UP, 0.16),
                        outline=a(UP, 0.6), width=2)
    _spaced(d, (PAD + 28, SH - 257), tag, tf, a(TEXT, 1), 3)
    foot = "Swipe  →"
    ff = F("Bold", 34)
    d.text((SW - PAD - d.textlength(foot, font=ff), SH - 262), foot, font=ff, fill=a(TEXT, 1))
    _foot(d)
    return Image.alpha_composite(img, layer).convert("RGB")


def slide(ex: Explainer, i: int) -> Image.Image:
    heading, body = ex.slides[i]
    img = _background(VIOLET, SW, SH)
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, "EXPLAINED", f"{i + 1}/{len(ex.slides)}")
    hf, hs = _fit(d, heading, "Black", 78, SW - 2 * PAD, 48)
    for size in (54, 50, 46, 42, 38):
        lines = _wrap(d, body, F("SemiBold", size), SW - 2 * PAD)
        if len(lines) * size * 1.38 < 560:
            break
    # Number, heading and body as one block, centred between the header and the footer.
    block = 170 + int(hs * 1.45) + int(len(lines) * size * 1.38)
    top = max(180, int((SH - 250 - block) / 2) + 60)
    d.text((PAD, top - 30), f"{i + 1:02d}", font=F("Black", 150), fill=a(VIOLET, 0.55))
    d.text((PAD, top + 170), heading, font=hf, fill=a(TEXT, 1))
    y = top + 170 + int(hs * 1.45)
    for line in lines:
        d.text((PAD, y), line, font=F("SemiBold", size), fill=a(TEXT_2, 1))
        y += int(size * 1.38)
    if i == len(ex.slides) - 1:
        cta = f"Send it to a friend who {ex.friend}"
        cf, _ = _fit(d, cta, "Bold", 34, SW - 2 * PAD - 60, 24)
        d.rounded_rectangle((PAD, SH - 230, SW - PAD, SH - 150), radius=40, fill=a(UP, 0.16),
                            outline=a(UP, 0.6), width=2)
        d.text((PAD + 30, SH - 210), cta, font=cf, fill=a(TEXT, 1))
    _foot(d)
    return Image.alpha_composite(img, layer).convert("RGB")


def story(cover_img: Image.Image) -> Image.Image:
    img = _background(VIOLET, 1080, 1920)
    layer = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    label = "NEW ON THE FEED"
    f = F("Bold", 32)
    _spaced(d, ((1080 - (sum(d.textlength(ch, font=f) + 3 for ch in label) - 3)) / 2, 170), label, f,
            a(TEXT, 1), 3)
    img = Image.alpha_composite(img, layer)
    card = cover_img.resize((900, 1125))
    img.paste(card, (90, 300))
    return img.convert("RGB")


def caption(ex: Explainer) -> str:
    parts = [f"📚 Explained: {ex.title}", ""]
    for heading, body in ex.slides:
        parts += [f"▪️ {heading}{'' if heading.endswith('?') else ':'} {body}"]
    parts += ["", "💾 Save this for later.", f"📤 Send it to a friend who {ex.friend}.",
              "🔔 Follow for AI stocks, Burry, Musk and market news every day.", "",
              "For education only, not investment advice.", "",
              f"#explained #investing101 {ex.hashtags} #stockmarket"]
    return "\n".join(parts)[:2200]


def build(out: Path, now: datetime | None = None, key: str = "") -> dict:
    now = (now or datetime.now(config.TZ)).astimezone(config.TZ)
    ex = next(e for e in EXPLAINERS if e.key == key) if key else pick(now.date())
    out.mkdir(parents=True, exist_ok=True)
    slides_dir = out / "slides"
    slides_dir.mkdir(exist_ok=True)
    first = cover(ex)
    first.save(slides_dir / "01.jpg", quality=92)
    for i in range(len(ex.slides)):
        slide(ex, i).save(slides_dir / f"{i + 2:02d}.jpg", quality=92)
    sq = Image.new("RGB", (1080, 1080))
    sq.paste(first.crop((0, 135, 1080, 1215)))
    sq.save(out / "post.jpg", quality=92)
    story(first).save(out / "story.jpg", quality=92)
    text = caption(ex)
    (out / "caption.txt").write_text(text)
    stamp = f"{now.date().isoformat()}-explain-{now:%H%M}"
    meta = {"theme": "explain", "date": now.date().isoformat(), "format": "carousel", "stamp": stamp,
            "explainer": ex.key, "title": ex.title}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"Explained ({ex.key}): {ex.title}\n\n{text}")
    return meta
