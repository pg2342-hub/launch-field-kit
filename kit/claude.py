"""One Claude call with a JSON schema, timed and priced. Used by the brief writer and the note writer."""

from __future__ import annotations

import json
import os
import time

MODEL = os.environ.get("KIT_MODEL", "claude-opus-5-5")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6  # USD per token, list price used for the cost column


def call(system: str, user: str, schema: dict, client=None) -> tuple[dict, dict]:
    import anthropic

    client = client or anthropic.Anthropic()
    t0 = time.time()
    msg = client.beta.messages.create(
        model=MODEL,
        max_tokens=8000,
        system=system,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": user}],
    )
    latency = time.time() - t0
    if msg.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    text = next(b.text for b in msg.content if b.type == "text")
    cost = msg.usage.input_tokens * PRICE_IN + msg.usage.output_tokens * PRICE_OUT
    return json.loads(text), {"model": msg.model, "latency_s": round(latency, 2), "cost_usd": round(cost, 5),
                              "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}
