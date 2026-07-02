"""A minimal email agent: receive -> reason -> reply.

Default POLL mode (no public URL needed): creates an inbox, prints its address,
then polls every 5s for new inbound messages. For each new one it drafts a reply
with OpenAI (when ``OPENAI_API_KEY`` is set, otherwise a canned reply) and sends
it back in-thread.

To switch to WEBHOOK mode instead of polling: register a webhook with
``client.webhooks.create(url=...)`` pointing at your public endpoint and reply
from your webhook handler. Polling is used here to keep the demo zero-config.
"""

from __future__ import annotations

import os
import time

from agentinbox import Client


def draft_reply(text: str) -> str:
    """Draft a reply with OpenAI if available, else a simple canned response."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "Thanks for your email! (This is an automated demo reply.)"
    from openai import OpenAI  # imported lazily so the demo runs without openai

    completion = OpenAI(api_key=api_key).chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a concise, friendly email assistant."},
            {"role": "user", "content": f"Reply to this email:\n\n{text}"},
        ],
    )
    return completion.choices[0].message.content or "Thanks for your email!"


def main() -> None:
    client = Client(
        api_key=os.environ["AGENTINBOX_API_KEY"],
        base_url=os.getenv("AGENTINBOX_BASE_URL", "http://localhost:8000"),
    )
    inbox = client.inboxes.create(display_name="Demo Agent")
    print(f"Agent inbox ready: {inbox['address']}  (email it to see a reply)")

    seen: set[str] = set()
    while True:
        for msg in client.messages.list(inbox["id"], direction="inbound", limit=20):
            if msg["id"] in seen:
                continue
            seen.add(msg["id"])
            print(f"New email from {msg['from_addr']}: {msg['subject']!r}")
            reply = draft_reply(msg.get("text_body") or "")
            client.messages.reply(msg["id"], text=reply)
            print(f"  -> replied: {reply[:60]}...")
        time.sleep(5)


if __name__ == "__main__":
    main()
