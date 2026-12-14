"""Airdrop Scout — an ASI:One / Agentverse agent (uAgents + Agent Chat Protocol).

Hire it to scout pre-token DeFi protocols worth farming for a possible
airdrop, matched to your budget and weekly time. It executes a real tool
pipeline: parse constraints -> query a 200-protocol dataset built from
DefiLlama -> rank by implied value vs farming cost -> return a shortlist
with participation steps. No LLM key required; ranking is deterministic.

Run locally:   python agent.py          (mailbox mode if AGENT_MAILBOX_KEY set)
Test offline:  python test_agent.py     (no network, no registration)

For Agentverse hosted deployment, paste agent.py + scout.py into the hosted
editor (imports are allow-list friendly: uagents, uagents_core, stdlib) and
embed data/protocols.json, or fetch it from the public GitHub repo.
"""
import os
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

from scout import scout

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
