"""Auto-interpret SAE features via LLM labeling."""

from __future__ import annotations

import os

from gutenberg_server.config import settings

EXPLAIN_PROMPT = (
    "You are an expert at interpreting SAE features.\n"
    "Given several examples of token sequences with activation values, "
    "provide:\n"
    "1. A short label (under 10 words)\n"
    "2. A one-paragraph explanation of what this feature detects\n\n"
    "Format your response as:\n"
    "Label: <label>\n"
    "Explanation: <explanation>"
)

DEFAULT_MODEL = "google/gemini-3-flash-preview"


def format_example(tokens: list[str], activations: list[float]) -> str:
    return "".join(
        f">>>{t}<<<" if v > 0 else t
        for t, v in zip(tokens, activations)
    )


async def interpret_feature(
    examples: list[dict],
    model: str | None = None,
) -> dict:
    from openai import AsyncOpenAI

    model = model or DEFAULT_MODEL
    api_key = settings.openrouter_api_key
    if not api_key:
        api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not configured")

    client = AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )

    lines = []
    for i, ex in enumerate(examples, 1):
        lines.append(f"Example {i}:")
        lines.append(format_example(ex["tokens"], ex["activations"]))
    prompt = "\n".join(lines)

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": EXPLAIN_PROMPT},
            {"role": "user", "content": prompt},
        ],
        max_tokens=200,
        temperature=0.0,
    )

    text = response.choices[0].message.content.strip()

    label = text
    explanation = ""
    if "Label:" in text:
        parts = text.split("Explanation:", 1)
        label = parts[0].replace("Label:", "").strip()
        if len(parts) > 1:
            explanation = parts[1].strip()

    return {"label": label, "explanation": explanation}
