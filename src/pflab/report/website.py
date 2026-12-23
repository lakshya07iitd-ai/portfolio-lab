"""The private website: one HTML file with search, company pages and a comparison.

It reads only the saved company.json files and calculates nothing. Numbers reach the browser as finished text,
with the raw value beside them for sorting. The Buy / Hold / Sell mark comes from
analyser/mark.py and is for the owner alone.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from ..analyser import flags as rules
from ..analyser import rivals
from .company import ICON, MARK, SCHEMA, body, cell_text, frame, month, page, pill

LIST = ("ROCE", "EBIT margin", "Revenue growth", "Cash conversion, 3 years", "Net debt / EBITDA", "P/E")
ORDER = ["No mark", "Sell", "Hold", "Buy"]
MOST = 4  # companies side by side

STYLE = """
nav{display:flex;flex-wrap:wrap;align-items:center;gap:4px 18px;padding:10px max(5vw,16px);border-bottom:1px solid var(--line)}
nav a{color:var(--ink);text-decoration:none;font-weight:600;padding:10px 0}nav a[aria-current]{box-shadow:inset 0 -3px var(--slab)}
nav small{margin-left:auto}a{color:inherit}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--s1);outline-offset:2px}
.bar{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:18px;align-items:end}.bar label{font-size:14px;font-weight:600;flex:1 1 240px}
.bar label+label{flex:0 1 230px}
input[type=search],select{display:block;width:100%;margin-top:4px;padding:10px 12px;min-height:44px;font:inherit;color:inherit;background:var(--bg);border:1px solid var(--zero);border-radius:6px}
button{min-height:44px;padding:8px 16px;font:600 16px/1.2 inherit;font-family:inherit;border:0;border-radius:6px;background:var(--ink);color:var(--bg);cursor:pointer}
button:disabled{opacity:.45;cursor:default}
#list td:nth-child(2){text-align:left}#list th:first-child{min-width:255px}#list thead th{white-space:normal;vertical-align:bottom}#list td small,.compare td small{display:block}
#list th:first-child a{font-weight:700;text-underline-offset:3px;display:inline-block;padding:6px 0}
#list input{width:22px;height:22px;vertical-align:-5px;margin:0 10px 0 0;accent-color:#257de0}
.empty{padding:20px 0}.compare th[scope=col] a{display:block}.compare td{white-space:normal;min-width:104px}
.compare td .pill{margin:0 0 4px 4px}.picks{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:18px}
.picks button{background:var(--line);color:var(--ink)}
@media(max-width:640px){.compare tbody th small{display:none}.compare th:first-child{min-width:104px}.compare td{min-width:92px}
.compare th,.compare td{padding-inline:6px}.compare .pill{border-radius:8px}#list th:first-child{min-width:0}
#list table,#list tbody{display:block}#list thead{display:none}
#list tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line);padding:12px 0}
#list tr[hidden]{display:none}#list th,#list td{border:0;padding:2px 8px 6px 0;text-align:left;white-space:normal}
#list th,#list td:nth-child(2){grid-column:1/-1}#list td[data-l]::before{content:attr(data-l);display:block;font-size:13px;color:var(--soft)}}
"""

SCRIPT = (
    """{
const D=JSON.parse(document.getElementById('data').textContent),by=Object.fromEntries(D.map(c=>[c.symbol,c]));
const $=id=>document.getElementById(id),el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x};
const rows=[...document.querySelectorAll('#list tbody tr')],picked=()=>rows.filter(r=>r.querySelector('input').checked).map(r=>r.dataset.s);
const views=['home','company','compare'];
function filter(){const words=$('q').value.toLowerCase().split(/\\s+/).filter(Boolean);let n=0;
for(const r of rows){const c=by[r.dataset.s],t=(c.name+' '+c.symbol+' '+c.industry).toLowerCase();r.hidden=!words.every(w=>t.includes(w));n+=!r.hidden}
$('none').hidden=n>0}
function sort(){const k=$('sort').value,body=rows[0]?.parentNode;if(!body)return;
const v=r=>by[r.dataset.s].sort[k]??null;
rows.sort((a,b)=>{const x=v(a),y=v(b);if(k!=='name'){if(x===null||y===null)return (x===null)-(y===null)||by[a.dataset.s].name.localeCompare(by[b.dataset.s].name);if(x!==y)return y-x}
return by[a.dataset.s].name.localeCompare(by[b.dataset.s].name)});body.append(...rows)}
function choose(){const n=picked().length;$('go').disabled=n<2;$('go').textContent=n<2?'Compare: tick 2 to """
    + str(MOST)
    + """':`Compare ${n} companies`;
for(const r of rows){const i=r.querySelector('input');i.disabled=!i.checked&&n>="""
    + str(MOST)
    + """}}
function compare(list){const box=$('table'),picks=$('picks');picks.replaceChildren();box.replaceChildren();
for(const s of list){const b=el('button',`Remove ${by[s].name}`);b.onclick=()=>{location.hash='compare/'+list.filter(x=>x!==s).join(',')};picks.append(b)}
if(list.length<"""
    + str(MOST)
    + """){const add=el('select');add.id='add';add.setAttribute('aria-label','Add a company');add.style.width='auto';add.style.margin='0';
add.append(new Option('Add a company…',''));for(const c of D)if(!list.includes(c.symbol))add.append(new Option(c.name,c.symbol));
add.onchange=()=>{location.hash='compare/'+[...list,add.value].join(',')};if(add.options.length>1)picks.append(add)}
if(!list.length){box.append(el('p','Add two or more companies to see them side by side.','empty'));return}
const t=el('table',null,'compare'),h=el('tr'),first=el('th','Measure');first.scope='col';h.append(first);
for(const s of list){const th=el('th');th.scope='col';const a=el('a',by[s].name);a.href='#'+encodeURIComponent(s);th.append(a,el('small',by[s].industry));h.append(th)}
const head=el('thead');head.append(h);const b=el('tbody');
const line=(name,small,fill)=>{const r=el('tr'),th=el('th',name);th.scope='row';if(small)th.append(el('small',small));r.append(th);for(const s of list){const d=el('td');fill(d,by[s]);r.append(d)}b.append(r)};
line('Accounts to',null,(d,c)=>{d.textContent=c.end});
line('Red flags','Limits not tested yet',(d,c)=>{for(const f of c.raised)d.append(el('span',f.name,'pill '+f.css));if(!c.raised.length)d.textContent='None raised';d.append(el('small',c.skipped+(c.context?"; read its note first":"")))});
line('Mark','Simple rule, no better than chance when tested',(d,c)=>d.append(el('span',c.mark.word,'pill '+c.mark.css)));
line('Price, 1 year',null,(d,c)=>{d.textContent=c.year});
D[0].cells.forEach((m,i)=>line(m.name,m.meaning,(d,c)=>{d.textContent=c.cells[i].text;if(c.cells[i].gap)d.className='gap'}));
t.append(head,b);box.append(t)}
function route(){let h='';try{h=decodeURIComponent(location.hash.slice(1))}catch{}
let v='home',title='Company analyser';
if(h.startsWith('compare')){v='compare';title='Compare companies';compare([...new Set(h.slice(8).split(','))].filter(s=>Object.hasOwn(by,s)).slice(0,"""
    + str(MOST)
    + """))}
else if(Object.hasOwn(by,h)){v='company';title=by[h].name;$('company').replaceChildren($('page-'+h).content.cloneNode(true))}
for(const x of views)$(x).hidden=x!==v;
$('to-home').toggleAttribute('aria-current',v==='home');$('to-compare').toggleAttribute('aria-current',v==='compare');
document.title=title}
$('q').oninput=filter;$('sort').onchange=sort;for(const r of rows)r.querySelector('input').onchange=choose;
$('go').onclick=()=>{location.hash='compare/'+picked().join(',')};
addEventListener('hashchange',()=>{route();scrollTo(0,0)});sort();filter();choose();route()}"""
)


def _skipped(flags: list[dict]) -> str:
    """Checks that say nothing about the company, so that "none raised" is never read as "all clear"."""
    counts = [
        (sum(f["status"] == s for f in flags), word)
        for s, word in ((rules.UNKNOWN, "not checked"), (rules.EXEMPT, "not applied"))
    ]
    return ", ".join(f"{n} {word}" for n, word in counts if n)


def _summary(d: dict) -> dict:
    raised = [f for f in d["flags"] if f["status"] in (rules.RAISED, rules.HIGH)]
    ratio = {r["name"]: r["values"][-1] for r in d["ratios"]}
    year = d["price_change"].get("1 year")
    return {
        "symbol": d["symbol"],
        "name": d["name"],
        "industry": d["industry"],
        "end": month(d["years"][-1]),
        "context": len(d["context"]),
        "raised": [{"name": f["flag"], "css": ICON[f["status"]][0]} for f in raised],
        "skipped": _skipped(d["flags"]),
        "mark": {"word": d["mark"]["word"], "css": MARK.get(d["mark"]["word"], "none")},
        "year": "unknown" if year is None else f"{year:.0f}%".replace("-", "−"),
        "cells": [
            {
                "name": r["name"],
                "meaning": r["meaning"],
                "text": cell_text(r["values"][-1], r["unit"]),
                "gap": r["values"][-1]["value"] is None,
            }
            for r in d["ratios"]
        ],
        "sort": {
            "flags": len(raised),
            "mark": ORDER.index(d["mark"]["word"]),
            "year": year,
            **{m: ratio[m]["value"] for m in LIST},
        },
    }


def website(docs: list[dict]) -> str:
    docs = sorted(docs, key=lambda d: d["name"].lower())
    data = [_summary(d) for d in docs]
    e = escape

    def row(c: dict) -> str:
        cell = {x["name"]: x for x in c["cells"]}
        n = len(c["raised"])
        flag = f'<span class="pill {"warn" if n else "none"}">{n} to look into</span>' if n else "None raised"
        cells = "".join(
            f'<td data-l="{e(m)}"{" class=gap" if cell[m]["gap"] else ""}>{cell[m]["text"]}</td>' for m in LIST
        )
        return (
            f'<tr data-s="{e(c["symbol"])}"><th scope="row"><input type="checkbox" aria-label="Compare {e(c["name"])}">'
            f'<a href="#{e(c["symbol"])}">{e(c["name"])}</a><small>{e(c["symbol"])} · {e(c["industry"])}</small></th>'
            f"<td>{pill(c['mark'])} {flag}<small>{c['skipped']}</small>{'<small>read the note first</small>' if c['context'] else ''}</td>{cells}</tr>"
        )

    by = {d["symbol"]: d for d in docs}
    options = "".join(f'<option value="{e(m)}">{e(m)}, highest first</option>' for m in LIST)
    heads = "".join(f'<th scope="col">{e(m)}</th>' for m in LIST)
    days = sorted({d["source"]["fetched"] for d in docs if d["source"]["fetched"]})
    fetched = "" if not days else days[0] if len(days) == 1 else f"{days[0]} to {days[-1]}"
    blob = json.dumps(data, allow_nan=False).replace("<", "\\u003c")
    pages = "".join(f'<template id="page-{e(d["symbol"])}">{body(d, by)}</template>' for d in docs)
    content = f"""<nav aria-label="Main"><a id="to-home" href="#">All companies</a><a id="to-compare" href="#compare/">Compare</a>
<small>Private. Data fetched {e(fetched or "on an unknown date")}</small></nav>
<main><div id="home"><header><h1>Company analyser</h1>
<p class="soft">Profit, debt, cash and red flags for {len(docs)} companies. Banks, lenders and insurers are not covered. For private study only.</p></header>
<section><div class="bar"><label for="q">Search<input id="q" type="search" placeholder="Name, symbol or industry" autocomplete="off"></label>
<label for="sort">Sort by<select id="sort"><option value="name">Name</option><option value="mark">Mark, Buy first</option><option value="year">Price over 1 year, highest first</option><option value="flags">Flags raised, most first</option>{options}</select></label>
<button id="go" type="button" disabled>Compare</button></div>
<div id="list" class="scroll"><table><thead><tr><th scope="col">Company</th><th scope="col" style="text-align:left">Mark and red flags</th>{heads}</tr></thead>
<tbody>{"".join(map(row, data))}</tbody></table></div>
<p id="none" class="empty" hidden>No company here matches. Add one with: pflab analyse SYMBOL</p>
<p class="soft" style="margin-top:18px">Marks: above the 200-day average with no red flag is Buy, below it with a flag is Sell, the rest is Hold. In our test the price half did no better than chance.</p>
<p class="soft">Last full year; P/E uses the latest price. A high or low number is not good or bad by itself: compare companies in the same industry.</p>
</section></div>
<div id="company" hidden></div>
<div id="compare" hidden><header><h1>Compare companies</h1>
<p class="soft">Last full year; price ratios use the latest price. Money in Rs crore. Most useful within one industry.</p></header>
<section><div id="picks" class="picks"></div><div id="table" class="scroll" tabindex="0" role="region" aria-label="Comparison"></div></section></div></main>
{pages}<script type="application/json" id="data">{blob}</script>"""
    return frame("Company analyser", content, STYLE, SCRIPT)


def build(folder: Path) -> int:
    """Compare every saved company with its rivals, then rewrite its files and index.html -> how many companies."""
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]
    docs = [d for d in docs if d.get("schema") == SCHEMA]
    rivals.add(docs)
    by = {d["symbol"]: d for d in docs}
    for d in docs:
        (folder / f"{d['symbol']}.json").write_text(json.dumps(d, indent=1, allow_nan=False), encoding="utf-8")
        (folder / f"{d['symbol']}.html").write_text(page(d, by), encoding="utf-8")
    (folder / "index.html").write_text(website(docs), encoding="utf-8")
    return len(docs)
