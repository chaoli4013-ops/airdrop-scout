"""Build the airdrop-scout dataset from DefiLlama's public protocols API.

Method (same approach as the Token Radar board this project grew out of):
  * Pre-token filter: no listed token symbol / no market cap on DefiLlama.
  * Implied value: TVL x median (market-cap / TVL) multiple of tokenised
    peers in the same category. This is a rough size signal, not a price
    prediction.
  * Farming-cost heuristic: rough capital + gas needed to be an active user,
    estimated from the chains the protocol runs on (L2 / non-EVM = cheap,
    Ethereum mainnet = expensive). Zero-cost routes (testnet / quests /
    social tasks) are flagged for protocols on cheap chains or with a
    points/testnet-style category.

Usage:  python build_data.py            # fetches live data
        python build_data.py --input protocols.json   # offline, from a file
Output: data/protocols.json  (top 200 pre-token protocols by implied value)
"""
import argparse
import json
import statistics
import urllib.request
from datetime import date
from pathlib import Path

API = "https://api.llama.fi/protocols"
OUT = Path(__file__).parent / "data" / "protocols.json"

CHEAP_CHAINS = {
    "Base", "Arbitrum", "Optimism", "Polygon", "BNB Chain", "Solana",
    "Avalanche", "zkSync Era", "Linea", "Scroll", "Mantle", "Blast",
    "Monad", "Berachain", "Sui", "Aptos", "Sei", "Near", "Starknet",
    "Robinhood Chain", "Arc", "Katana", "Unichain", "Corn", "Hyperliquid L1",
}
EXCLUDE_CATEGORIES = {"CEX", "Chain", "Bridge Aggregator", "Bridge",
                      "Canonical Bridge", "Wrapped Tokens", "Liquid Staking"}


def is_pre_token(p):
    # A listed symbol means the token exists even if DefiLlama has no mcap
    # for this sub-protocol (e.g. Aave V3). Only symbol-less = pre-token.
    symbol = (p.get("symbol") or "").strip()
    return symbol in ("", "-")


def farm_cost(chains):
    """Rough (capital_usd, gas_usd, zero_cost_possible) heuristic."""
    chains = set(chains or [])
    if chains & CHEAP_CHAINS:
        return 50, 3, True
    if "Ethereum" in chains:
        return 500, 60, False
    return 150, 15, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="local protocols JSON instead of fetching")
    args = ap.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text())
    else:
        req = urllib.request.Request(API, headers={"User-Agent": "airdrop-scout/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = json.loads(r.read())

    # category peer multiples from tokenised protocols
    multiples = {}
    for p in raw:
        tvl, mcap = p.get("tvl") or 0, p.get("mcap") or 0
        if tvl > 1e7 and mcap > 0 and not is_pre_token(p):
            multiples.setdefault(p.get("category") or "Other", []).append(mcap / tvl)
    peer_mult = {c: statistics.median(v) for c, v in multiples.items() if len(v) >= 2}
    global_mult = statistics.median([m for v in multiples.values() for m in v])

    rows = []
    for p in raw:
        tvl = p.get("tvl") or 0
        if not is_pre_token(p) or tvl < 3e6:
            continue
        cat = p.get("category") or "Other"
        if cat in EXCLUDE_CATEGORIES:
            continue
        mult = peer_mult.get(cat, global_mult)
        capital, gas, zero = farm_cost(p.get("chains"))
        rows.append({
            "name": p["name"],
            "slug": p.get("slug"),
            "category": cat,
            "chains": (p.get("chains") or [])[:6],
            "tvl_usd": round(tvl),
            "change_7d_pct": p.get("change_7d"),
            "implied_value_usd": round(tvl * mult),
            "peer_multiple": round(mult, 3),
            "farm_capital_usd": capital,
            "farm_gas_usd": gas,
            "zero_cost_route": zero,
            "url": p.get("url"),
            "listed_at": p.get("listedAt"),
        })

    rows.sort(key=lambda r: r["implied_value_usd"], reverse=True)
    rows = rows[:200]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(
        {"as_of": str(date.today()), "source": API, "count": len(rows),
         "protocols": rows}, indent=1))
    print(f"wrote {len(rows)} protocols to {OUT}")
    for r in rows[:5]:
        print(f"  {r['name']}: TVL ${r['tvl_usd']/1e9:.2f}B, "
              f"implied ${r['implied_value_usd']/1e9:.2f}B, {r['category']}")


if __name__ == "__main__":
    main()
