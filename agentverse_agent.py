"""Airdrop Scout — single-file Agentverse hosted agent.

Paste this whole file into the Agentverse hosted-agent editor. It implements
the Agent Chat Protocol so the agent can be found and hired inside ASI:One:
tell it your budget / hours per week / "zero cost" and it scouts pre-token
DeFi protocols worth farming for a possible airdrop, ranked by implied value
vs. farming cost, with concrete participation steps.

Data: the 200-protocol dataset (built from DefiLlama, see build_data.py in
the repo) is fetched at runtime from the public GitHub repo and cached in
memory for 6 hours. Fallback chain: memory cache -> GitHub raw -> local
data/protocols.json (when run from the repo) -> embedded top-15 snapshot,
so the agent always answers even if the network fetch fails.

Repo: https://github.com/chaoli4013-ops/airdrop-scout
"""
import json
import math
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

DATA_URL = ("https://raw.githubusercontent.com/chaoli4013-ops/"
            "airdrop-scout/main/data/protocols.json")
CACHE_TTL_SECONDS = 6 * 3600
_cache = {"data": None, "fetched_at": 0.0}

# Embedded top-15 snapshot (2026-12-14) so the agent still answers offline.
_FALLBACK_JSON = '''{"as_of": "2026-12-14", "source": "embedded fallback (top 15)", "count": 15, "protocols": [{"name": "RocketSwap Anubis V2", "category": "Dexs", "chains": ["Anubis"], "tvl_usd": 439268151, "change_7d_pct": 3.728432955688149, "implied_value_usd": 405183828, "farm_capital_usd": 150, "farm_gas_usd": 15, "zero_cost_route": true, "url": ""}, {"name": "Sentora Curator", "category": "Risk Curators", "chains": ["Ethereum", "Ink", "Solana", "Tempo", "Plasma"], "tvl_usd": 2568355218, "change_7d_pct": 2.4641094325455555, "implied_value_usd": 401593368, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://sentora.com/"}, {"name": "Steakhouse Financial", "category": "Risk Curators", "chains": ["Base", "Ethereum", "Robinhood Chain", "Arbitrum", "Solana", "X Layer"], "tvl_usd": 2156570892, "change_7d_pct": 6.110892416959899, "implied_value_usd": 337205913, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://www.steakhouse.financial/"}, {"name": "Bittensor dTAO", "category": "Dexs", "chains": ["Bittensor"], "tvl_usd": 252350306, "change_7d_pct": -3.7218418375873625, "implied_value_usd": 232769580, "farm_capital_usd": 150, "farm_gas_usd": 15, "zero_cost_route": true, "url": "https://bittensor.com"}, {"name": "Gauntlet", "category": "Risk Curators", "chains": ["Base", "Binance", "Ethereum", "Arbitrum", "Arc", "X Layer"], "tvl_usd": 1331580369, "change_7d_pct": 2.834019295035091, "implied_value_usd": 208208678, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://www.gauntlet.xyz"}, {"name": "Tydro", "category": "Lending", "chains": ["Ink"], "tvl_usd": 632564793, "change_7d_pct": 24.3984973341623, "implied_value_usd": 177409534, "farm_capital_usd": 150, "farm_gas_usd": 15, "zero_cost_route": true, "url": "https://tydro.com/"}, {"name": "USDD", "category": "CDP", "chains": ["Tron", "Ethereum", "Binance"], "tvl_usd": 1005580830, "change_7d_pct": 20.339531860123955, "implied_value_usd": 170281096, "farm_capital_usd": 500, "farm_gas_usd": 60, "zero_cost_route": false, "url": "https://usdd.io/"}, {"name": "Nonce Capital", "category": "Risk Curators", "chains": ["Ethereum", "Optimism"], "tvl_usd": 433470280, "change_7d_pct": 1.9292974815578106, "implied_value_usd": 67778315, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://nonce-capital.xyz/"}, {"name": "Defi Saver Asset Management", "category": "CDP Manager", "chains": ["Ethereum", "Arbitrum", "Optimism", "Base"], "tvl_usd": 413124561, "change_7d_pct": 10.711352355540484, "implied_value_usd": 64597016, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://defisaver.com/"}, {"name": "BitFi Basis", "category": "Basis Trading", "chains": ["Binance", "Ethereum", "Pharos", "Base", "Solana", "Bitlayer"], "tvl_usd": 184816265, "change_7d_pct": 9.952495779414988, "implied_value_usd": 50198589, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://www.bitfi.one"}, {"name": "Polymarket International", "category": "Prediction Market", "chains": ["Polygon"], "tvl_usd": 290599873, "change_7d_pct": -2.626651565636706, "implied_value_usd": 45438801, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://polymarket.com"}, {"name": "Galaxy Curation", "category": "Risk Curators", "chains": ["Stable", "Arc", "Ethereum", "Solana", "Base", "Robinhood Chain"], "tvl_usd": 283947113, "change_7d_pct": 108.21377728382419, "implied_value_usd": 44398562, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://www.galaxy.com/"}, {"name": "CIAN Yield Layer", "category": "Yield Aggregator", "chains": ["Mantle", "Ethereum", "Arbitrum", "Optimism", "Base", "Binance"], "tvl_usd": 254360353, "change_7d_pct": 10.487370517676695, "implied_value_usd": 41799312, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://yieldlayer.cian.app/vaults/0xB13aa2d0345b0439b064f26B82D8dCf3f508775d?chainId=1&utm_source=TPFDZE"}, {"name": "Veda", "category": "Onchain Capital Allocator", "chains": ["Ink", "Ethereum", "Optimism", "Monad", "Plasma", "Hyperliquid L1"], "tvl_usd": 1260674237, "change_7d_pct": 1.40881480452623, "implied_value_usd": 37852685, "farm_capital_usd": 50, "farm_gas_usd": 3, "zero_cost_route": true, "url": "https://veda.tech"}, {"name": "Nado Spot", "category": "Dexs", "chains": ["Ink"], "tvl_usd": 39465456, "change_7d_pct": 1.2758780080503414, "implied_value_usd": 36403195, "farm_capital_usd": 150, "farm_gas_usd": 15, "zero_cost_route": true, "url": "https://app.nado.xyz?join=sP6or8A"}]}'''


def load_protocols():
    """Memory cache -> GitHub raw -> local file -> embedded fallback."""
    now = time.time()
    if _cache["data"] and now - _cache["fetched_at"] < CACHE_TTL_SECONDS:
        return _cache["data"]
    data = None
    try:
        req = urllib.request.Request(DATA_URL, headers={"User-Agent": "airdrop-scout"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        data = None
    if not data or not data.get("protocols"):
        local = Path(__file__).parent / "data" / "protocols.json"
        try:
            data = json.loads(local.read_text())
        except Exception:
            data = json.loads(_FALLBACK_JSON)
    _cache.update(data=data, fetched_at=now)
    return data


DISCLAIMER = (
    "\n\n---\n*Not financial advice. Implied values are rough size signals "
    "(TVL x peer market-cap multiple), not price predictions. Airdrops are "
    "never guaranteed; many protocols never launch a token. Never pay for "
    "\"airdrop access\", never share a seed phrase, and use a fresh wallet "
    "for farming.*"
)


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


agent = Agent(
    name="airdrop-scout",
    seed=os.environ.get("AGENT_SEED", "airdrop-scout-dev-seed-change-me"),
    port=8001,
    mailbox=os.environ.get("AGENT_MAILBOX_KEY") or None,
)

protocol = Protocol(spec=chat_protocol_spec)


@protocol.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(
        sender,
        ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id
        ),
    )
    text = "".join(
        item.text for item in msg.content if isinstance(item, TextContent)
    ).strip()
    ctx.logger.info(f"scout request from {sender}: {text[:120]!r}")
    try:
        reply = scout(text) if text else scout("zero cost, 2 hours per week")
    except Exception as exc:  # never leave the user hanging
        ctx.logger.exception("scout failed")
        reply = (f"Sorry, my data lookup hit an error ({exc}). "
                 "Try again, or tell me a budget like \"$100, 2 hours a week\".")
    await ctx.send(
        sender,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid4(),
            content=[TextContent(type="text", text=reply),
                     EndSessionContent(type="end-session")],
        ),
    )


@protocol.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    ctx.logger.info(f"ack from {sender} for {msg.acknowledged_msg_id}")


agent.include(protocol, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
