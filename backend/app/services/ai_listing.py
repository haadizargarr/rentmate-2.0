"""AI Listing Service.

Provides functions to generate rental listing content using the AI provider.
"""

from __future__ import annotations

import json
from typing import Any, cast

from app.services.ai_provider import (
    AIProviderError,
    BaseAIProvider,
    get_ai_provider,
)


def _get_provider() -> BaseAIProvider:
    return get_ai_provider()


async def generate_listing(property_details: dict[str, Any]) -> dict[str, Any]:
    """Generate title, description, summary, and selling points.

    ``property_details`` is a dict containing the required fields.
    Returns a dict with keys: title, description, summary, selling_points.
    """
    provider = _get_provider()
    user_msg = (
        "You are a professional rental listing copywriter. Using only the supplied "
        "property information, create a concise title (max 8 words), a compelling "
        "description (150-250 words), a short summary (1-2 sentences), and a list "
        "of 3-5 key selling points. Do not invent any details."
        f"\n\nProperty information:\n{json.dumps(property_details, indent=2)}"
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You must respond with a JSON object containing the fields: "
                "title, description, summary, selling_points (list of strings)."
            ),
        },
        {"role": "user", "content": user_msg},
    ]
    raw = await provider.chat(messages)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AIProviderError("AI response was not valid JSON") from exc

    required = {"title", "description", "summary", "selling_points"}
    if not isinstance(data, dict) or not required.issubset(data.keys()):
        raise AIProviderError("AI response missing required fields")
    return cast(dict[str, Any], data)


async def improve_description(
    existing_description: str, property_details: dict[str, Any]
) -> dict[str, Any]:
    """Rewrite an existing description professionally.

    Returns a dict with ``title``, ``description``, ``summary``, ``selling_points``.
    """
    provider = _get_provider()
    user_msg = (
        "You are a professional rental listing copywriter. Rewrite the following description "
        "to make it more professional and attractive, keeping the same factual information. "
        "Also provide a concise title, a short summary, and key selling points."
        f"\n\nOriginal description:\n{existing_description}\n\n"
        f"Property information:\n{json.dumps(property_details, indent=2)}"
    )
    messages = [
        {
            "role": "system",
            "content": (
                "Respond with JSON containing title, description, summary, selling_points (list)."
            ),
        },
        {"role": "user", "content": user_msg},
    ]
    raw = await provider.chat(messages)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AIProviderError("AI response was not valid JSON") from exc
    required = {"title", "description", "summary", "selling_points"}
    if not isinstance(data, dict) or not required.issubset(data.keys()):
        raise AIProviderError("AI response missing required fields")
    return cast(dict[str, Any], data)
