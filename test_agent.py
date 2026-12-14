"""Offline tests: parsing, ranking, and a simulated ASI:One chat round-trip.

Run: python test_agent.py   (exit code 0 = all pass, no network needed)
"""
import asyncio
import sys
from datetime import datetime, timezone
from uuid import uuid4

from scout import load_protocols, parse_request, scout, shortlist

FAILURES = []


def check(name, cond, detail=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")
    if not cond:
        FAILURES.append(name)


def test_parse():
    r = parse_request("I have $100 and 2 hours per week, zero cost preferred")
    check("parse budget", r["budget_usd"] == 0, str(r))  # zero-cost wins
    r = parse_request("budget $500, 5h/week, Base and lending")
    check("parse $500/5h/base/lending",
          r["budget_usd"] == 500 and r["hours_per_week"] == 5
          and "base" in r["chains"] and "Lending" in r["categories"], str(r))
    r = parse_request("预算200，每周3小时，零成本")
    check("parse Chinese", r["zero_cost"] and r["hours_per_week"] == 3, str(r))
    r = parse_request("top 3 airdrops")
    check("parse top3", r["limit"] == 3, str(r))


def test_ranking():
    data = load_protocols()
    check("dataset has 200 protocols", data["count"] == 200, str(data["count"]))
    req = parse_request("zero cost, 2 hours per week")
    picks = shortlist(data["protocols"], req)
    check("zero-cost picks all have zero-cost route",
          all(p["zero_cost_route"] for p in picks),
          ", ".join(p["name"] for p in picks))
    req = parse_request("$50 budget")
    picks = shortlist(data["protocols"], req)
    check("budget picks affordable or zero-cost",
          all(p["farm_capital_usd"] + p["farm_gas_usd"] <= 50
              or p["zero_cost_route"] for p in picks),
          ", ".join(p["name"] for p in picks))


def test_scout_output():
    out = scout("zero cost, 2 hours per week")
    check("output has shortlist + disclaimer",
          "Airdrop shortlist" in out and "Not financial advice" in out)
    check("output has steps", "official" in out)
    print("\n--- sample reply (zero cost, 2h/week) ---\n" + out + "\n")


def test_chat_roundtrip():
    """Simulate ASI:One sending a ChatMessage to the agent handler."""
    from uagents_core.contrib.protocols.chat import ChatMessage, TextContent
    import agent as agent_mod

    sent = []

    class FakeCtx:
        class logger:
            @staticmethod
            def info(*a): pass
            @staticmethod
            def exception(*a): pass

        async def send(self, dest, msg):
            sent.append((dest, msg))

    msg = ChatMessage(
        timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
        content=[TextContent(type="text",
                             text="I have $100, 2 hours a week. What should I farm?")],
    )
    handler = None
    for proto in agent_mod.agent.protocols.values():
        for model, fn in getattr(proto, "_on_message_handlers", {}).items():
            if "ChatMessage" in str(model):
                handler = fn
    if handler is None:  # fall back to the module-level function
        handler = agent_mod.handle_message
    asyncio.run(handler(FakeCtx(), "agent1qtest-sender", msg))

    kinds = [type(m).__name__ for _, m in sent]
    check("handler acks then replies", kinds == ["ChatAcknowledgement", "ChatMessage"],
          str(kinds))
    reply_text = "".join(
        c.text for c in sent[-1][1].content if isinstance(c, TextContent))
    check("reply is a shortlist", "Airdrop shortlist" in reply_text)
    print("\n--- simulated ASI:One reply ($100, 2h/week) ---\n" + reply_text + "\n")


if __name__ == "__main__":
    test_parse()
    test_ranking()
    test_scout_output()
    test_chat_roundtrip()
    print("ALL PASS" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)
