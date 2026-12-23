"""The company page: `document` turns the analysis into plain data (company.json); `page` draws only that data.

`page` never calculates a ratio. A website can read the same JSON.
"""

from __future__ import annotations

import math
from html import escape

import pandas as pd

from ..analyser import flags as rules
from ..analyser import metrics
from ..data.indianapi import Company

SCHEMA = 2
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
    "This is information for study, not advice to buy or sell.",
]


def _clean(v: float) -> float | None:
    return None if pd.isna(v) else round(float(v), 4)


def document(c: Company, opinion: str | None, comparison: list[str]) -> dict:
    r = metrics.ratios(c)
    ratio = {
        m: [
            {"period": p if p == metrics.LATEST else f"{p:%Y-%m-%d}", "value": _clean(v), "why": w}
            for p, v, w in r.loc[r.metric == m, ["period", "value", "why"]].itertuples(index=False)
        ]
        for m in metrics.METRICS
    }
    flags = rules.check(c, opinion)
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
        "flags": flags[["flag", "kind", "status", "evidence"]].to_dict("records"),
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


def body(d: dict, years: int = 5) -> str:
    """The company's page without the frame around it."""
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
{context}<section><h2>Key numbers</h2><div class="tiles">{tiles}</div></section>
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


def page(d: dict) -> str:
    return frame(f"{d['name']} accounts", body(d))
