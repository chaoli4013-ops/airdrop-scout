# Airdrop Scout — 空投机会侦察 Agent

An ASI:One / Agentverse agent you can **hire to scout airdrop opportunities**:
tell it your budget, weekly time, or "zero cost", and it queries a dataset of
**200 pre-token DeFi protocols**, ranks them by implied value vs. farming
cost, and returns a shortlist with concrete participation steps — entirely
inside an ASI:One conversation, no frontend needed.

Built for the **Merry Shipmas 2026 Fetch.ai challenge** ("Build an AI Agent
That Gets Hired").

## The problem it solves

Airdrop hunting is a real, time-consuming job: hundreds of pre-token
protocols, each with different chains, capital needs and gas costs. Doing
this research manually takes hours and most people either farm randomly or
pay for dubious "alpha" groups. Airdrop Scout does the screening in seconds,
matched to *your* constraints, with honest cost estimates and safety
warnings. That is the job it gets hired for.

## How it works (real tool execution, not a chat wrapper)

1. **Parse** the user's constraints from free text (budget, hours/week,
   zero-cost, preferred chain/category; English and Chinese).
2. **Query** `data/protocols.json` — 200 pre-token protocols built from
   DefiLlama's public API by `build_data.py`:
   - pre-token filter (no listed token symbol),
   - *implied value* = TVL × median market-cap/TVL multiple of tokenised
     peers in the same category (a size signal, not a price prediction),
   - farming-cost heuristic from chain gas levels (L2/non-EVM cheap,
     Ethereum mainnet expensive), zero-cost-route flag.
3. **Rank** by value-for-effort score, filter by the user's budget /
   zero-cost / chain / category constraints.
4. **Reply** via the **Agent Chat Protocol** (`AgentChatProtocol 0.3.0`)
   with a markdown shortlist, per-protocol steps, and a
   not-financial-advice disclaimer. Deterministic — no LLM key required.

## Run / test

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # uagents >= 0.25.5

python test_agent.py                   # offline tests, no network/registration
python build_data.py                   # optional: refresh dataset from DefiLlama
python agent.py                        # run the uAgent locally (port 8001)
```

`test_agent.py` covers request parsing (EN/ZH), ranking constraints, output
format, and a simulated ASI:One `ChatMessage` round-trip (ack → shortlist
reply). All tests pass offline.

Example prompts to try in ASI:One:

- "I have $100 and 2 hours a week. What should I farm?"
- "Zero cost only, top 3"
- "预算200，每周3小时，零成本"
- "$500 budget, Base, lending protocols"

## Deploy on Agentverse (free tier)

1. Create a **Hosted Agent** on [agentverse.ai](https://agentverse.ai)
   (Basic plan is free: hosted agents + mailbox included, no card needed;
   log in at least once every 30 days to keep the mailbox active).
2. Paste `agent.py` + `scout.py` into the hosted editor (imports are
   allow-list friendly: `uagents`, `uagents_core`, stdlib only) and include
   `data/protocols.json`, or fetch it from this repo at startup.
3. Enable the chat protocol / publish the manifest so the agent is
   discoverable and directly usable in [ASI:One](https://asi1.ai).
4. Set a real `AGENT_SEED` via environment/secret — never commit it.

Alternatively run `agent.py` anywhere with `AGENT_MAILBOX_KEY` set for
mailbox mode and register the local agent on Agentverse.

## Files

| File | Purpose |
|---|---|
| `agent.py` | uAgent + Agent Chat Protocol handler |
| `scout.py` | Framework-free parsing / ranking / reply logic |
| `build_data.py` | Rebuilds the dataset from DefiLlama's public API |
| `data/protocols.json` | 200 pre-token protocols (snapshot) |
| `test_agent.py` | Offline test suite |
| `requirements.txt` | `uagents>=0.25.5` |

## Disclaimer

Not financial advice. Implied values are rough size signals, not price
predictions. Airdrops are never guaranteed; many protocols never launch a
token. Never pay for "airdrop access", never share a seed phrase, and use a
fresh wallet for farming.
