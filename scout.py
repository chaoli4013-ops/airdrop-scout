"""Airdrop opportunity scout: pure ranking logic, no framework deps.

Input: free-text user request (budget / hours per week / zero-cost / chain /
category preferences, English or Chinese). Output: a markdown shortlist of
pre-token protocols ranked by implied value per unit of farming cost, each
with concrete participation steps. Always carries a not-financial-advice
disclaimer. Kept framework-free so it can be unit-tested without uAgents
and reused inside an Agentverse hosted agent (allow-listed imports only).
"""
import json
import math
import re
from pathlib import Path

DATA = Path(__file__).parent / "data" / "protocols.json"

DISCLAIMER = (
    "\n\n---\n*Not financial advice. Implied values are rough size signals "
    "(TVL x peer market-cap multiple), not price predictions. Airdrops are "
    "never guaranteed; many protocols never launch a token. Never pay for "
    "\"airdrop access\", never share a seed phrase, and use a fresh wallet "
    "for farming.*"
)


def load_protocols(path=DATA):
    return json.loads(Path(path).read_text())


def parse_request(text):
    """Extract budget / hours / preferences from free text (EN + ZH)."""
    t = (text or "").lower()
    req = {"budget_usd": None, "hours_per_week": None, "zero_cost": False,
           "chains": [], "categories": [], "limit": 5}

    m = re.search(r"\$\s*(\d+(?:\.\d+)?)\s*(k)?", t) or \
        re.search(r"budget[^0-9]{0,12}(\d+(?:\.\d+)?)\s*(k)?", t) or \
        re.search(r"预算[^0-9]{0,6}(\d+(?:\.\d+)?)\s*(k|千)?", t)
    if m:
        req["budget_usd"] = float(m.group(1)) * (1000 if m.group(2) else 1)

    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hours?|小时)\s*(?:/|per|a|每)?\s*(?:week|周)?", t)
    if m:
        req["hours_per_week"] = float(m.group(1))

    if any(k in t for k in ("zero cost", "zero-cost", "free only", "no money",
                            "零成本", "免费", "不花钱", "没钱")):
        req["zero_cost"] = True
        req["budget_usd"] = 0

    for chain in ("base", "arbitrum", "solana", "ethereum", "polygon",
                  "bnb", "optimism", "monad", "berachain", "sui"):
        if chain in t:
            req["chains"].append(chain)

    for cat, keys in {
        "Dexs": ("dex", "swap", "交易所"),
        "Lending": ("lending", "借贷"),
        "Derivatives": ("perp", "derivative", "合约", "永续"),
        "Yield": ("yield", "收益"),
        "RWA": ("rwa", "real world"),
    }.items():
        if any(k in t for k in keys):
            req["categories"].append(cat)

    m = re.search(r"top\s*(\d+)", t)
    if m:
        req["limit"] = max(1, min(10, int(m.group(1))))
    return req


def score(p, req):
    """Value-for-effort score: log implied value, penalised by cost."""
    value = math.log10(max(p["implied_value_usd"], 1))
    cost = p["farm_capital_usd"] + p["farm_gas_usd"] * 4
    if req["zero_cost"] and p["zero_cost_route"]:
        cost = min(cost, 5)
    s = value * 10 - math.log10(cost + 1) * 6
    if (p.get("change_7d_pct") or 0) > 5:
        s += 1.5  # growing TVL = likely still incentivising users
    return s


def shortlist(protocols, req):
    pool = protocols
    if req["zero_cost"]:
        pool = [p for p in pool if p["zero_cost_route"]]
    if req["budget_usd"] is not None and not req["zero_cost"]:
        pool = [p for p in pool
                if p["farm_capital_usd"] + p["farm_gas_usd"] <= req["budget_usd"]
                or p["zero_cost_route"]]
    if req["chains"]:
        pool = [p for p in pool if any(
            c in " ".join(p["chains"]).lower() for c in req["chains"])] or pool
    if req["categories"]:
        pool = [p for p in pool if p["category"] in req["categories"]] or pool
    # Few hours/week -> prefer cheap-chain, set-and-forget style protocols
    ranked = sorted(pool, key=lambda p: score(p, req), reverse=True)
    return ranked[: req["limit"]]


def steps_for(p, req):
    chains = ", ".join(p["chains"][:3]) or "its native chain"
    if req["zero_cost"] or p["farm_capital_usd"] == 0:
        return (f"1. Open {p['url'] or 'the official site'} (only from official links). "
                f"2. Join testnet/quests/points tasks if offered — no deposit. "
                f"3. Do 2-3 genuine actions weekly on {chains}; keep the same wallet. "
                f"4. Watch official channels for a snapshot/token announcement.")
    return (f"1. Bridge ~${p['farm_capital_usd']} to {chains} (est. gas ${p['farm_gas_usd']}). "
            f"2. Use the core product weekly (deposit/swap/trade small amounts). "
            f"3. Keep activity consistent for 4+ weeks; vary amounts, don't sybil. "
            f"4. Watch official channels for a snapshot/token announcement.")


def money(n):
    if n >= 1e9:
        return f"${n/1e9:.2f}B"
    if n >= 1e6:
        return f"${n/1e6:.0f}M"
    return f"${n/1e3:.0f}K"


def scout(text, data=None):
    """Main entry: user text -> markdown shortlist."""
    data = data or load_protocols()
    req = parse_request(text)
    picks = shortlist(data["protocols"], req)

    budget = ("zero-cost only" if req["zero_cost"] else
              f"budget ${req['budget_usd']:.0f}" if req["budget_usd"] is not None
              else "no budget stated")
    hours = (f", ~{req['hours_per_week']:g}h/week"
             if req["hours_per_week"] else "")
    lines = [
        f"## Airdrop shortlist for you ({budget}{hours})",
        f"Scanned {data['count']} pre-token protocols "
        f"(data as of {data['as_of']}, DefiLlama). Ranked by implied value "
        f"vs. farming cost:\n",
    ]
    for i, p in enumerate(picks, 1):
        lines.append(
            f"**{i}. {p['name']}** — {p['category']} on "
            f"{', '.join(p['chains'][:3])}\n"
            f"   TVL {money(p['tvl_usd'])} · implied value "
            f"{money(p['implied_value_usd'])} · est. farming cost "
            f"${p['farm_capital_usd']} capital + ${p['farm_gas_usd']} gas"
            f"{' · zero-cost route possible' if p['zero_cost_route'] else ''}\n"
            f"   {steps_for(p, req)}"
        )
    lines.append(
        "\nWant me to re-rank? Tell me a budget (e.g. \"$100\"), hours per "
        "week, \"zero cost\", or a chain/category you prefer.")
    return "\n".join(lines) + DISCLAIMER
