"""The company page: `document` turns the analysis into plain data (company.json); `page` draws only that data.

`page` never calculates a ratio. A website can read the same JSON.
"""

from __future__ import annotations

import math
from html import escape

import pandas as pd

from ..analyser import flags as rules
from ..analyser import metrics
from ..analyser.mark import BUY, SELL, mark
from ..data.indianapi import Company

SCHEMA = 4
MEANING = {
    "ROCE": "Operating profit earned on each Rs 100 of money used in the business, from owners and lenders",
    "Cash conversion, 3 years": "How much of the reported profit arrived as cash. Near or above 1 is reassuring",
    "Interest cover (approx.)": "How many times operating profit pays the interest. Uses interest paid in cash",
    "Net debt / EBITDA": "Years of earnings before depreciation needed to repay net debt. Negative means net cash",
    "Cash left after capex and interest": "Operating cash less investment and interest, before lease payments. Rs crore",
    "EV / EBIT": "Price of the whole business, debt included, for each rupee of operating profit",
    "EBIT margin": "Operating profit from each Rs 100 of sales, without other income and one-offs",
    "Revenue growth": "Change in sales from the year before",
    "Receivable days": "How long customers take to pay, on average",
    "P/E": "Price for each rupee of profit",
    "Revenue growth, 3 years a year": "Average yearly growth in sales over 3 years",
    "Profit growth": "Change in the owners' profit from the year before",
    "EBITDA margin": "Operating profit before depreciation from each Rs 100 of sales",
    "Net margin": "Final profit from each Rs 100 of sales",
    "ROE": "Profit earned on each Rs 100 of the owners' money",
    "Debt / equity": "Debt for each rupee of owners' money. Includes leases",
    "Net debt / EBITDA, less short-term investments": "The same, also counting funds the company could sell quickly",
    "Cash left after capex and interest, 3 years": "The 3-year total. Rs crore",
    "Accrual gap": "Profit not yet received in cash, as a share of assets. High needs explaining",
    "Inventory days, on sales": "How many days of sales are held as stock",
    "Current ratio": "Short-term assets for each rupee due within a year",
    "P/B": "Price for each rupee of the owners' money",
}
TILES = ("ROCE", "EBIT margin", "Cash conversion, 3 years", "Net debt / EBITDA", "Interest cover (approx.)", "P/E")
LIMITS = [
    "The figures have not been compared with the annual report.",
    "They come from indianapi.in, which does not say where it gets them or whether it is licensed. Private use only.",
    "Limits for cash conversion, accruals, days, cover and debt are untested. A flag is a question, not proof.",
    "Debt includes leases. Cash left is before lease payments.",
    "The Buy, Hold and Sell marks are a simple rule for the owner's own study. They are not advice, and must not be shared.",
]


def _clean(v: float) -> float | None:
    return None if pd.isna(v) else round(float(v), 4)


def document(c: Company, opinion: str | None, comparison: list[str], prices: pd.DataFrame | None = None) -> dict:
    r = metrics.ratios(c)
    ratio = {
        m: [
            {"period": p if p == metrics.LATEST else f"{p:%Y-%m-%d}", "value": _clean(v), "why": w}
            for p, v, w in r.loc[r.metric == m, ["period", "value", "why"]].itertuples(index=False)
        ]
        for m in metrics.METRICS
    }
    flags = rules.check(c, opinion)[["flag", "kind", "status", "evidence"]].to_dict("records")
    history, change = None, {}
    if prices is not None:
        history = {
            "dates": [f"{t:%Y-%m-%d}" for t in prices.index],
            "close": [_clean(v) for v in prices.close],
            "average": [_clean(v) for v in prices.average],
        }
        for years in (1, 5):
            then = prices.close[: prices.index[-1] - pd.DateOffset(years=years) + pd.Timedelta(days=9)]
            if len(then) and prices.index[0] <= prices.index[-1] - pd.DateOffset(years=years) + pd.Timedelta(days=9):
                change[f"{years} year{'s' if years > 1 else ''}"] = _clean(
                    100 * (prices.close.iloc[-1] / then.iloc[-1] - 1)
                )
    y = c.years
    accounts = {k: [_clean(v) for v in y[k]] for k in ("revenue", "ebit", "profit", "cfo", "debt", "cash")}
    accounts["net_debt"] = [_clean(v) for v in y.debt - y.cash]
    return {
        "schema": SCHEMA,
        "symbol": c.symbol,
        "name": c.name,
        "industry": c.industry,
        "isin": c.isin,
        "price": {"value": _clean(c.price), "date": c.price_date, "market_cap": _clean(c.market_cap)},
        "source": {"name": "indianapi.in", "fetched": c.fetched, "money": "Rs crore"},
        "years": [f"{e:%Y-%m-%d}" for e in y.index],
        "accounts": accounts,
        "ratios": [
            {"name": m, "unit": u, "headline": h, "meaning": MEANING[m], "values": ratio[m]}
            for m, (u, h) in metrics.METRICS.items()
        ],
        "flags": flags,
        "prices": history,
        "clues": {"text": c.description, "peers": c.peers},
        "price_change": change,
        "mark": mark(flags, prices),
        "context": [*c.warnings, *metrics.context(c)],
        "notes": [*metrics.notes(c), *comparison],
        "limits": LIMITS,
    }


def rupees(v: float, places: int = 0) -> str:
    """Indian digit grouping: 1075675 -> 10,75,675."""
    whole, _, part = f"{abs(v):.{places}f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while head:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return ("−" if v < 0 and float(whole + "." + (part or "0")) else "") + tail + (f".{part}" if part else "")


def month(day: str) -> str:
    return f"{pd.Timestamp(day):%b %Y}"


def cell_text(cell: dict, unit: str) -> str:
    if cell["value"] is None:
        return "not meaningful" if cell["why"] == metrics.NOT_MEANINGFUL else "unknown"
    return rupees(cell["value"]) if unit == "cr" else metrics.show(cell["value"], "", unit).replace("-", "−")


def _ticks(low: float, high: float) -> list[float]:
    span = (high - low) or 1.0
    step = 10 ** math.floor(math.log10(span / 3))
    step *= next(k for k in (1, 2, 5, 10) if span / (step * k) <= 4)
    return [i * step for i in range(math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9) + 1)]


def _chart(title: str, years: list[str], series: list[tuple[str, list]], unit: str) -> str:
    """Bars by year. One axis; two series at most; every value is also in the figures table."""
    known = [v for _, vs in series for v in vs if v is not None]
    if not known:
        return f"<figure><figcaption><b>{escape(title)}</b></figcaption><p>unknown</p></figure>"
    lakh = unit == "cr" and max(map(abs, _ticks(min(0, *known), max(0, *known)))) >= 1e5
    scale, places = (1e5, 1) if lakh else (1, 0)
    sub = "%" if unit == "%" else "Rs lakh crore" if lakh else "Rs crore"
    ticks = _ticks(min(0, *known) / scale, max(0, *known) / scale)
    w, h, left, top, bottom = 400, 210, 48, 12, 26
    lo, hi = ticks[0], ticks[-1]

    def yy(v: float) -> float:
        return top + (h - top - bottom) * (hi - v) / (hi - lo)

    label = (lambda t: f"{t:g}".replace("-", "−")) if lakh or unit == "%" else rupees
    out = [
        f'<line x1="{left}" x2="{w}" y1="{yy(t):.1f}" y2="{yy(t):.1f}" class="{"base" if abs(t) < 1e-9 else "grid"}"/>'
        f'<text x="{left - 6}" y="{yy(t) + 4:.1f}" text-anchor="end">{label(t)}</text>'
        for t in ticks
    ]
    band = (w - left) / len(years)
    bar = min(24.0, (band * 0.7 - 2 * (len(series) - 1)) / len(series))
    for i, year in enumerate(years):
        mid = left + band * (i + 0.5)
        x0 = mid - (bar * len(series) + 2 * (len(series) - 1)) / 2
        lines = []
        for k, (name, vs) in enumerate(series):
            v = vs[i]
            shown = "unknown" if v is None else f"{v:.1f}%" if unit == "%" else f"Rs {rupees(v)} crore"
            lines.append(f"{name}: {shown.replace('-', '−')}")
            if v is None:
                continue
            x, a, b = x0 + k * (bar + 2), yy(0), yy(v / scale)
            size, r = abs(b - a), min(4.0, abs(b - a), bar / 2)
            s = 1 if b < a else -1  # up or down from the zero line
            if size > 0.2:
                out.append(
                    f'<path class="s{k + 1}" d="M{x:.1f} {a:.1f}V{b + s * r:.1f}Q{x:.1f} {b:.1f} {x + r:.1f} {b:.1f}'
                    f'H{x + bar - r:.1f}Q{x + bar:.1f} {b:.1f} {x + bar:.1f} {b + s * r:.1f}V{a:.1f}Z"/>'
                )
        tip = f"Year to {month(year)}"
        out.append(f'<text x="{mid:.1f}" y="{h - 6}" text-anchor="middle">{year[2:4]}</text>')
        out.append(
            f'<rect class="hit" x="{left + band * i:.1f}" y="0" width="{band:.1f}" height="{h - bottom}" tabindex="0" '
            f'role="img" aria-label="{tip}. {escape("; ".join(lines))}" data-tip="{tip}|{escape("|".join(lines))}"/>'
        )
    key = "".join(f'<span><i class="k{k + 1}"></i>{escape(n)}</span>' for k, (n, _) in enumerate(series))
    legend = f'<div class="key">{key}</div>' if len(series) > 1 else ""
    return (
        f"<figure><figcaption><b>{escape(title)}</b> <small>{sub}, year to {pd.Timestamp(years[-1]):%B}</small></figcaption>{legend}"
        f'<svg viewBox="0 0 {w} {h}" role="group" aria-label="{escape(title)}">{"".join(out)}</svg></figure>'
    )


def _headline(flags: list[dict]) -> tuple[str, str]:
    raised = [f["flag"] for f in flags if f["status"] in (rules.RAISED, rules.HIGH)]
    unknown = [f["flag"] for f in flags if f["status"] == rules.UNKNOWN]
    first = f"{raised[0]}{''.join(', ' + n.lower() for n in raised[1:])}" if raised else "No red flag raised"
    rest = f"{len(raised)} to look into. " if raised else ""
    if unknown:
        rest += f"{len(unknown)} of {len(flags)} checks could not be done: {'; '.join(n[0].lower() + n[1:] for n in unknown)}."
    return first, rest


# "Not found" rather than "clear": "clear: profit does not cover interest" would read as its opposite
TESTED = (
    "We tested the price half of this rule on five years of these companies. "
    "Shares above their average did no better afterwards than shares below it. The flag half is untested."
)
MARK = {BUY: "good", SELL: "bad"}


def pill(m: dict) -> str:
    return f'<span class="pill {MARK.get(m["word"], "none")}">{escape(m["word"])}</span>'


def _price_chart(p: dict) -> str:
    """Weekly closing price with the 200-day average."""
    close, average, dates = p["close"], p["average"], p["dates"]
    known = [v for v in close + average if v is not None]
    ticks = _ticks(min(known), max(known))
    w, h, left, top, bottom = 400, 230, 52, 12, 26
    lo, hi, last = ticks[0], ticks[-1], max(len(dates) - 1, 1)

    def at(i: int, v: float) -> str:
        return f"{left + (w - left - 4) * i / last:.1f} {top + (h - top - bottom) * (hi - v) / (hi - lo):.1f}"

    def line(values: list, css: str) -> str:
        path = "L".join(at(i, v) for i, v in enumerate(values) if v is not None)
        return f'<path class="{css}" d="M{path}"/>'

    places = 0 if hi - lo >= 5 else 1
    out = []
    for t in ticks:
        y = at(0, t).split()[1]
        out.append(f'<line x1="{left}" x2="{w}" y1="{y}" y2="{y}" class="grid"/>')
        out.append(f'<text x="{left - 6}" y="{float(y) + 4:.1f}" text-anchor="end">{rupees(t, places)}</text>')
    out += [line(average, "l2"), line(close, "l1")]
    seen = dates[0][:4]
    for i, day in enumerate(dates):
        if day[:4] != seen:
            seen = day[:4]
            out.append(f'<text x="{at(i, lo).split()[0]}" y="{h - 6}" text-anchor="middle">{seen}</text>')
    step = max(1, round(len(dates) / 52))
    width = (w - left - 4) * step / last
    for i in range(len(dates) - 1, -1, -step):
        x = float(at(i, lo).split()[0])
        mean = "" if average[i] is None else f"|200-day average: Rs {rupees(average[i], places)}"
        out.append(
            f'<rect class="hit" x="{x - width / 2:.1f}" y="0" width="{width:.1f}" height="{h - bottom}" '
            f'data-tip="{pd.Timestamp(dates[i]):%d %b %Y}|Price: Rs {rupees(close[i], places)}{mean}"/>'
        )
    return (
        "<figure><figcaption><b>Share price</b> <small>Rs, weekly, adjusted for splits and bonus shares</small></figcaption>"
        '<div class="key"><span><i class="k1"></i>Price</span><span><i class="k2"></i>200-day average</span></div>'
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Share price since {month(dates[0])}">{"".join(out)}</svg></figure>'
    )


def _price_section(d: dict, names: dict[str, str]) -> str:
    e, m = escape, d["mark"]
    facts = "".join(
        f"<li>{'Up' if v >= 0 else 'Down'} {abs(v):.0f}% over {'the last year' if k == '1 year' else k}, without dividends.</li>"
        for k, v in d["price_change"].items()
    )
    moves = d.get("moves") or {"rivals": {}, "least": []}
    if moves["rivals"]:
        o, v = max(moves["rivals"].items(), key=lambda x: x[1])
        close = "closely" if v >= 0.6 else "partly" if v >= 0.3 else "only a little"
        facts += f"<li>Moves {close} with {e(names.get(o, o))} (correlation {v:.2f}). Owning both spreads less risk the closer this is to 1.</li>"
    if moves["least"]:
        least = ", ".join(f"{e(names.get(o, o))} ({v:.2f})".replace("-", "−") for o, v in moves["least"])
        facts += f"<li>Moved least like it in this list: {least}. Past links can change, most of all in a crash.</li>"
    chart = _price_chart(d["prices"]) if d["prices"] else "<p>No price history.</p>"
    return (
        f'<section><h2>Price and mark</h2><div class="two">{chart}<div><p class="mark">{pill(m)} {e(m["why"])}</p>'
        f'<p class="soft">Buy means above the average with no red flag. Sell means below it with one. Anything else is Hold. {TESTED}</p>'
        f"<ul>{facts}</ul></div></div></section>"
    )


def _about_section(d: dict) -> str:
    e, a = escape, d.get("about")
    weak = " ".join(d.get("weak") or ["Nothing stands out in these accounts, though they cannot show everything."])
    parts = [("What it does", a["does"])] if a else []
    parts.append(("Where it looks weak now", weak))
    if a:
        parts += [("What could change", a["future"]), ("Why people keep using it", a["people"])]
    text = "".join(f"<div><h3>{t}</h3><p>{e(p)}</p></div>" for t, p in parts)
    by = (
        ""
        if not a
        else '<p class="soft">Background written by AI in December 2026, not checked line by line. The weak points come from the figures.</p>'
    )
    return f'<section><h2>The company in short</h2><div class="two">{text}</div>{by}</section>'


def _rival_section(d: dict, others: dict[str, dict]) -> str:
    r = d.get("rivals")
    if not r:
        return ""
    e = escape
    if not r["symbols"]:
        return f"<section><h2>Against its rivals</h2><p>Not compared. {e(r['note'])}</p></section>"
    unit = {x["name"]: x["unit"] for x in d["ratios"]}

    def latest(x: dict, name: str) -> dict:
        return next(q["values"] for q in x["ratios"] if q["name"] == name)[-1]

    def row(x: dict, own: bool = False) -> str:
        cells = "".join(f"<td>{cell_text(latest(x, f['name']), f['unit'])}</td>" for f in heads)
        year = x["price_change"].get("1 year")
        cells += f"<td>{'unknown' if year is None else f'{year:.0f}%'.replace('-', '−')}</td>"
        name = f"<b>{e(x['name'])}</b>" if own else f'<a href="#{e(x["symbol"])}">{e(x["name"])}</a>'
        return f'<tr{" class=own" if own else ""}><th scope="row">{name}</th>{cells}</tr>'

    heads = [f | {"unit": unit[f["name"]]} for f in r["figures"]]
    rivals = [others[s] for s in r["symbols"] if s in others]
    middle = "".join(
        f"<td>{'unknown' if f['middle'] is None else cell_text({'value': f['middle'], 'why': ''}, f['unit'])}</td>"
        for f in heads
    )
    said = []
    for result, text in (
        ("ahead", "Ahead of its rivals on"),
        ("behind", "Behind them on"),
        ("level", "About level on"),
    ):
        got = [f["name"] for f in r["figures"] if f["result"] == result and f["name"] != "P/E"]
        if got:
            said.append(f"{text} {_plain(got)}.")
    pe = next(f["result"] for f in r["figures"] if f["name"] == "P/E")
    if pe in ("higher", "lower"):
        said.append(f"Its P/E is {pe} than theirs.")
    heading = (
        f"Against its rivals: {r['group'] if r['group'] == 'IT services' else r['group'].lower()}" if r["group"] else ""
    )
    chosen = "".join(
        f"<li><b>{e(others[p['symbol']]['name'])}</b> ({'likely' if p['sure'] else 'possible'}): {e('; '.join(p['why']))}.</li>"
        for p in r.get("picks", [])
        if p["symbol"] in others
    )
    if chosen:
        heading = "Against its likely rivals"
        chosen = f"<p>Picked by the competitor finder, not by hand. About 1 in 8 picks was wrong when we tested it.</p><ul>{chosen}</ul>"
    link = "#compare/" + ",".join([d["symbol"], *r["symbols"]][:4])
    label = "Rival" if len(rivals) == 1 else "Middle of its rivals"
    return (
        f"<section><h2>{heading}</h2>"
        f"<p>{e(' '.join(said))}</p>{f'<p>{e(r["note"])}</p>' if r['note'] else ''}"
        f'{chosen}<div class="scroll" tabindex="0" role="region" aria-label="Rivals"><table class="rivals"><thead><tr><th scope="col">Company</th>'
        f'{"".join(f"<th scope=col>{e(f['name'])}</th>" for f in heads)}<th scope="col">Price, 1 year</th></tr></thead><tbody>{row(d, True)}'
        f"{''.join(map(row, rivals))}"
        + (f'<tr class="mid"><th scope="row">{label}</th>{middle}<td></td></tr>' if len(rivals) > 1 else "")
        + f'</tbody></table></div><p class="sitelink"><a href="{e(link)}">Compare them on every measure</a></p></section>'
    )


def _plain(names: list[str]) -> str:
    words = {
        "Revenue growth, 3 years a year": "3-year sales growth",
        "Cash conversion, 3 years": "cash conversion",
        "Net debt / EBITDA": "debt",
        "EBIT margin": "margin",
    }
    got = [words.get(n, n) for n in names]
    return got[0] if len(got) == 1 else f"{', '.join(got[:-1])} and {got[-1]}"


ICON = {
    rules.HIGH: ("bad", "!!", "Look into first"),
    rules.RAISED: ("warn", "!", "Look into"),
    rules.UNKNOWN: ("none", "?", "Unknown"),
    rules.EXEMPT: ("none", "–", "Not applied"),
    rules.CLEAR: ("good", "✓", "Not found"),
}

STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#101418);--ink:light-dark(#101418,#eef1f4);
--soft:light-dark(#5b646e,#a3adb8);--line:light-dark(#e3e6ea,#2b323a);--zero:light-dark(#aab2bb,#59636e);
--s1:light-dark(#257de0,#338ced);--s2:light-dark(#f47230,#e76624);--slab:#ffd84a}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Manrope,system-ui,-apple-system,"Segoe UI",sans-serif}
header,section,footer{padding:28px max(5vw,16px)}header>*,section>*,footer>*{max-width:1180px;margin-inline:auto}
h1{font-size:clamp(30px,5vw,46px);line-height:1.05;margin-block:0 8px}h2{font-size:22px;margin-block:0 14px}
p{margin-block:0 8px}small,.soft{color:var(--soft);font-size:14px}
.slab{background:var(--slab);color:#101418}.slab h2{font-size:clamp(24px,3.6vw,34px);line-height:1.12;margin-bottom:8px}
.context{padding-bottom:0}.context ul{margin-block:0;padding-left:20px}.context li{max-width:75ch}
h3{font-size:16px;margin-block:0 2px}.mark{font-size:18px}
.pill{display:inline-block;padding:1px 10px;border-radius:99px;font-size:14px;font-weight:600}.mark .pill{font-size:18px;padding:3px 16px;margin-right:6px}
.l1,.l2{fill:none;stroke-width:2;stroke-linejoin:round}.l1{stroke:var(--s1)}.l2{stroke:var(--s2)}
.own th,.own td{background:color-mix(in srgb,var(--slab) 22%,transparent)}.own th:first-child{padding-left:8px}.mid th,.mid td{font-weight:600;border-top:2px solid var(--zero)}
.two ul:not(.flags){padding-left:20px}.two figure{margin-bottom:16px}.rivals thead th{white-space:normal;vertical-align:bottom}.sitelink{margin-top:12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:22px}
.tiles b{display:block;font-size:30px;line-height:36px}.tiles .gap{font-size:18px}
.tiles span{display:block;font-weight:600;font-size:14px}.tiles small{display:block;line-height:1.35;margin-top:4px}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:34px 56px}
@media(max-width:640px){.charts{grid-template-columns:minmax(0,1fr)}}
figure{margin:0}svg{width:100%;height:auto;display:block;margin-top:6px}
svg text{fill:var(--soft);font-size:12px;font-variant-numeric:tabular-nums}
.grid{stroke:var(--line)}.base{stroke:var(--zero)}.s1,.k1{fill:var(--s1);background:var(--s1)}
.s2,.k2{fill:var(--s2);background:var(--s2)}.hit{fill:transparent;outline:0}
.hit:hover,.hit:focus-visible{fill:color-mix(in srgb,var(--ink) 7%,transparent)}
.key{display:flex;gap:16px;font-size:14px;margin-top:4px}.key i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
.flags{list-style:none;padding:0;margin-block:0 24px}
.flags li{display:grid;grid-template-columns:28px minmax(0,1fr);gap:2px 12px;padding:10px 0;border-top:1px solid var(--line)}
.flags i{grid-row:span 2;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font:700 13px/1 system-ui}
.bad{background:#dc3c3d;color:#fff}.warn{background:#fbb315;color:#0b0b0b}.good{background:#0b7d1c;color:#fff}
.none{background:var(--line);color:var(--ink)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 48px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}
th,td{padding:9px 10px;border-top:1px solid var(--line);text-align:right;vertical-align:top;white-space:nowrap;font-variant-numeric:tabular-nums}
th:first-child{text-align:left;white-space:normal;min-width:150px;padding-left:0}tbody th small{display:block;font-weight:400;line-height:1.35}
.gap{color:var(--soft);font-size:13px;white-space:normal}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--bg);padding:8px 10px;border-radius:6px;font-size:14px;max-width:260px;z-index:2}
#tip div:first-child{opacity:.75;font-size:13px}
"""
# one listener for the whole document, so it also works for pages the website shows later
SCRIPT = """{const t=document.getElementById('tip');
const show=(e,x,y)=>{t.replaceChildren(...e.dataset.tip.split('|').map(s=>{const d=document.createElement('div');d.textContent=s;return d}));
t.hidden=false;t.style.left=Math.max(8,Math.min(x+12,innerWidth-t.offsetWidth-8))+'px';t.style.top=Math.max(8,y-t.offsetHeight-12)+'px'};
const at=e=>e.target.closest?.('.hit');
addEventListener('pointermove',e=>{const h=at(e);if(h)show(h,e.clientX,e.clientY);else t.hidden=true});
addEventListener('pointerdown',e=>{const h=at(e);if(h)show(h,e.clientX,e.clientY)});
addEventListener('focusin',e=>{const h=at(e);if(h&&h.matches(':focus-visible')){const r=h.getBoundingClientRect();show(h,r.left,r.top+40)}});
addEventListener('focusout',()=>{t.hidden=true});addEventListener('hashchange',()=>{t.hidden=true})}"""


def body(d: dict, others: dict[str, dict] | None = None, years: int = 5) -> str:
    """The company's page without the frame around it. `others`: the saved data of its rivals, by symbol."""
    others = others or {}
    ratio = {r["name"]: r for r in d["ratios"]}
    e = escape

    def newest(name: str) -> str:
        r = ratio[name]
        known = r["values"] and r["values"][-1]["value"] is not None
        return f"<b{'' if known else ' class=gap'}>{cell_text(r['values'][-1], r['unit']) if r['values'] else 'unknown'}</b>"

    first, rest = _headline(d["flags"])
    price = d["price"]
    cap = "" if price["market_cap"] is None else f" · market value Rs {rupees(price['market_cap'])} crore"
    end = f"{pd.Timestamp(d['years'][-1]):%B %Y}"
    tiles = "".join(f"<div><span>{e(n)}</span>{newest(n)}<small>{e(ratio[n]['meaning'])}</small></div>" for n in TILES)

    def flag(f: dict) -> str:
        css, sign, word = ICON[f["status"]]
        return f'<li><i class="{css}" aria-hidden="true">{sign}</i><b>{word}: {e(f["flag"])}</b><small>{e(f["evidence"])}</small></li>'

    order = list(ICON)
    listed = sorted(d["flags"], key=lambda f: order.index(f["status"]))
    kinds = {kind: "".join(flag(f) for f in listed if f["kind"] == kind) for kind in ("fact", "watch")}
    context = "".join(f"<li>{e(n)}</li>" for n in d["context"])
    context = f'<section class="context"><h2>Know this first</h2><ul>{context}</ul></section>' if context else ""
    a, ys = d["accounts"], d["years"]
    roce = {v["period"]: v["value"] for v in ratio["ROCE"]["values"]}
    charts = "".join(
        [
            _chart("Revenue", ys, [("Revenue", a["revenue"])], "cr"),
            _chart(
                "Profit and the cash it brought in", ys, [("Profit", a["profit"]), ("Operating cash", a["cfo"])], "cr"
            ),
            _chart("ROCE", ys[1:] or ys, [("ROCE", [roce.get(y) for y in (ys[1:] or ys)])], "%"),
            _chart("Net debt (below zero = net cash)", ys, [("Net debt", a["net_debt"])], "cr"),
        ]
    )
    shown = [metrics.LATEST, *ys[: -years - 1 : -1]]  # newest first, so a phone shows it without scrolling

    def row(r: dict) -> str:
        by = {v["period"]: v for v in r["values"]}
        cells = "".join(
            f"<td{'' if by[p]['value'] is not None else ' class=gap'}>{cell_text(by[p], r['unit'])}</td>"
            if p in by
            else "<td></td>"
            for p in shown
        )
        return f'<tr><th scope="row">{e(r["name"])}<small>{e(r["meaning"])}</small></th>{cells}</tr>'

    heads = "".join(f'<th scope="col">{"Now" if p == metrics.LATEST else month(p)}</th>' for p in shown)
    money = "".join(
        f'<tr><th scope="row">{n}</th><td></td>'
        + "".join(f"<td>{'unknown' if v is None else rupees(v)}</td>" for v in a[k][: -years - 1 : -1])
        + "</tr>"
        for n, k in (
            ("Revenue", "revenue"), ("Operating profit (EBIT)", "ebit"), ("Profit", "profit"),
            ("Operating cash", "cfo"), ("Debt, with leases", "debt"), ("Cash", "cash"),
        )
    )  # fmt: skip
    notes = "".join(f"<li>{e(n)}</li>" for n in [*d["notes"], *d["limits"]])
    return f"""<header><h1>{e(d["name"])}</h1>
<p class="soft">{e(d["symbol"])} · {e(d["industry"])} · Rs {rupees(price["value"], 2) if price["value"] is not None else "unknown"} on {e(price["date"])}{cap}</p></header>
<section class="slab"><h2>{e(first)}</h2><p>{e(rest)} Accounts to {end}.</p></section>
{context}{_about_section(d)}<section><h2>Key numbers</h2><div class="tiles">{tiles}</div></section>
{_price_section(d, {s: x["name"] for s, x in others.items()})}{_rival_section(d, others)}
<section><h2>Over the years</h2><div class="charts">{charts}</div></section>
<section><h2>Red flags</h2><div class="two"><div><p><b>What the accounts state</b></p><ul class="flags">{kinds["fact"]}</ul></div>
<div><p><b>Worth looking into</b> <small>limits not tested yet</small></p><ul class="flags">{kinds["watch"]}</ul></div></div></section>
<section><h2>All figures</h2><p class="soft">Money in Rs crore. "Now" uses the latest price.</p>
<div class="scroll" tabindex="0" role="region" aria-label="All figures"><table><thead><tr><th scope="col">Measure</th>{heads}</tr></thead>
<tbody>{"".join(map(row, d["ratios"]))}{money}</tbody></table></div></section>
<footer><h2>Read this before relying on it</h2><ul>{notes}</ul>
<p class="soft">Source: {e(d["source"]["name"])}, fetched {e(d["source"]["fetched"] or "on an unknown date")}.</p></footer>"""


def frame(title: str, content: str, style: str = "", script: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{escape(title)}</title><style>{STYLE}{style}</style></head><body>
{content}
<div id="tip" role="status" hidden></div><script>{SCRIPT}{script}</script></body></html>
"""


def page(d: dict, others: dict[str, dict] | None = None) -> str:
    return frame(f"{d['name']} accounts", body(d, others), ".sitelink{display:none}")
