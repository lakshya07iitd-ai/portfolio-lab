"""Finds the 2-3 closest competitors of any company among the saved ones, and says why.

Four clues, each from 0 to 1 (price from -1), added with fixed weights:
  text      shared rare words in the two business descriptions (as Hoberg and Phillips do with product text)
  price     weekly share prices moving together once the market's own move is taken out
  listed    the source names one as a peer of the other
  industry  the source gives both the same industry label
A clue that is missing for a pair is left out and the rest count for more. The weights were set by hand, not fitted:
fitted weights were no better on groups held out (DECISIONS.md). This is a suggestion, never a fact.
"""

from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pandas as pd

WEIGHTS = {"text": 1.0, "price": 1.0, "listed": 0.3, "industry": 0.2}
SURE, POSSIBLE = 0.35, 0.28  # score for "likely" and "possible"; below that it is not shown
MOST = 3
NOT_A_GROUP = {
    "hindustan",
    "bharat",
    "indian",
    "india",
    "national",
    "united",
    "general",
    "global",
    "the",
}  # shared by chance
WEEKS = 52
COMMON = set(
    "the and are its with for from through also other company companies limited ltd india indian based engaged business "
    "businesses segment segments include includes including which various offers products services product service has "
    "operates primarily principally range such used manufacturing manufacture manufactures sale sales sells selling".split()
)


def _words(text: str, name: str) -> Counter:
    own = set(re.findall(r"[a-z]+", name.lower()))
    found = (w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in COMMON and w not in own)
    return Counter(re.sub(r"ies$", "y", w) if w.endswith("ies") else re.sub(r"s$", "", w) for w in found)


def plain(name: str) -> str:
    """A company name without the parts that sources write differently."""
    return re.sub(r"\b(ltd|limited|india|company|co|corporation|corp|the)\b|[^a-z0-9]", "", name.lower())


def sisters(a: str, b: str) -> bool:
    """Same first name, so probably the same owner (Adani Green, Adani Power). Sisters do not compete."""
    first = [re.split(r"[^a-z0-9&]+", x.lower())[0] for x in (a, b)]
    return first[0] == first[1] and first[0] not in NOT_A_GROUP


def clues(docs: list[dict]) -> tuple[dict[str, np.ndarray], np.ndarray, list[str]]:
    """Each clue as a company-by-company table (NaN where missing), the word weights, and the words."""
    n = len(docs)
    counts = [_words(d["clues"]["text"], d["name"]) for d in docs]
    seen = Counter(w for c in counts for w in c)
    words = sorted(w for w, k in seen.items() if k >= 2)
    table = np.array([[(1 + np.log(c[w])) * np.log(n / seen[w]) if c[w] else 0.0 for w in words] for c in counts])
    table = table.reshape(n, len(words))
    size = np.linalg.norm(table, axis=1, keepdims=True)
    table = np.divide(table, size, out=np.zeros_like(table), where=size > 0)
    has = size[:, 0] > 0
    text = np.where(np.outer(has, has), table @ table.T, np.nan)

    prices = {
        i: pd.Series(d["prices"]["close"], index=d["prices"]["dates"], dtype=float)
        for i, d in enumerate(docs)
        if d["prices"]
    }
    moves = np.log(pd.DataFrame(prices).sort_index()).diff().reindex(columns=range(n))
    market = moves.mean(axis=1)
    own = moves.apply(lambda c: c - market * (c.cov(market) / market[c.notna()].var()) if c.count() > 2 else c)
    price = own.corr(min_periods=WEEKS).to_numpy()

    names = [plain(d["name"]) for d in docs]
    lists = [{plain(p) for p in d["clues"]["peers"]} for d in docs]
    listed = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(n):
            said = [names[b] in lists[a] for a, b in ((i, j), (j, i)) if lists[a]]
            if said:
                listed[i, j] = sum(said) / len(said)
    labels = [d["industry"] for d in docs]
    industry = np.array([[float(a == b) if a and b else np.nan for b in labels] for a in labels])
    return {"text": text, "price": price, "listed": listed, "industry": industry}, table, words


def scores(found: dict[str, np.ndarray]) -> np.ndarray:
    """Weighted average of the clues that exist for each pair."""
    stack = np.stack([found[k] for k in WEIGHTS])
    weight = np.array(list(WEIGHTS.values()))[:, None, None] * ~np.isnan(stack)
    total = (np.nan_to_num(stack) * weight).sum(axis=0) / np.maximum(weight.sum(axis=0), 1e-9)
    # with neither text nor prices there is too little to go on
    total[np.isnan(found["text"]) & np.isnan(found["price"])] = 0
    np.fill_diagonal(total, -1)
    return total


def find(docs: list[dict]) -> dict[str, list[dict]]:
    """symbol -> its closest competitors, best first: symbol, score, sure?, why."""
    if len(docs) < 2:
        return {d["symbol"]: [] for d in docs}
    found, table, words = clues(docs)
    total = scores(found)
    out = {}
    for i, d in enumerate(docs):
        rows = []
        total[i, [k for k, o in enumerate(docs) if sisters(d["name"], o["name"])]] = -1
        for j in np.argsort(-total[i], kind="stable")[:MOST]:
            if total[i, j] < POSSIBLE:
                break
            why = []
            shared = table[i] * table[j]
            top = [words[k] for k in np.argsort(-shared)[:4] if shared[k] > 0.01]
            if top:
                why.append(f"both describe: {', '.join(top)}")
            if found["price"][i, j] >= 0.2:
                why.append(f"prices move together beyond the market ({found['price'][i, j]:.2f})")
            if found["listed"][i, j] > 0:
                why.append("named as a peer by the source")
            if found["industry"][i, j] == 1:
                why.append("same industry label")
            rows.append(
                {
                    "symbol": docs[j]["symbol"],
                    "score": round(float(total[i, j]), 2),
                    "sure": bool(total[i, j] >= SURE),
                    "why": why,
                }
            )
        out[d["symbol"]] = rows
    return out
