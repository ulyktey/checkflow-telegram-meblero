"""Persist token usage metadata and summarize estimated API charges."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from shared.audit import engine

# USD per million tokens, verified against OpenAI's published API prices.
MODEL_PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-6-luna": (0.10, 0.01, 0.50),  # uncached input, cached input, output
}


def record_response_usage(model: str, operation: str, usage: Any) -> None:
    if usage is None:
        return
    input_tokens = max(0, int(getattr(usage, "input_tokens", 0) or 0))
    output_tokens = max(0, int(getattr(usage, "output_tokens", 0) or 0))
    details = getattr(usage, "input_tokens_details", None)
    cached = max(0, min(input_tokens, int(getattr(details, "cached_tokens", 0) or 0)))
    with engine.begin() as connection:
        connection.execute(
            text("""INSERT INTO openai_usage_events
                     (model, operation, input_tokens, cached_input_tokens, output_tokens)
                   VALUES (:model, :operation, :input, :cached, :output)"""),
            {"model": model[:120], "operation": operation, "input": input_tokens,
             "cached": cached, "output": output_tokens},
        )


def _cost(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float | None:
    rates = MODEL_PRICES.get(model)
    if rates is None:
        return None
    regular, cached, output = rates
    return round(((input_tokens - cached_tokens) * regular + cached_tokens * cached + output_tokens * output) / 1_000_000, 8)


def get_usage_summary() -> dict[str, Any]:
    with engine.connect() as connection:
        totals = connection.execute(text("""SELECT model, count(*) AS calls,
                 sum(input_tokens) AS input_tokens, sum(cached_input_tokens) AS cached_input_tokens,
                 sum(output_tokens) AS output_tokens
                 FROM openai_usage_events GROUP BY model ORDER BY model""")).mappings().all()
        daily = connection.execute(text("""SELECT created_at::date AS day, model,
                 sum(input_tokens) AS input_tokens, sum(cached_input_tokens) AS cached_input_tokens,
                 sum(output_tokens) AS output_tokens
                 FROM openai_usage_events WHERE created_at >= now() - interval '90 days'
                 GROUP BY created_at::date, model ORDER BY day DESC, model""")).mappings().all()
    def format_row(row: Any) -> dict[str, Any]:
        values = {key: int(row[key] or 0) for key in ("input_tokens", "cached_input_tokens", "output_tokens")}
        return {**dict(row), **values, "day": row["day"].isoformat() if "day" in row else None,
                "cost_usd": _cost(row["model"], values["input_tokens"], values["cached_input_tokens"], values["output_tokens"])}
    return {"totals": [format_row(row) for row in totals], "daily": [format_row(row) for row in daily]}
