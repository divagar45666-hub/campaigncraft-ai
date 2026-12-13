"""Optional LLM enrichment through the Claude API.

CampaignCraft AI works fully offline with its template engine + ML model. When
the ANTHROPIC_API_KEY environment variable is set, the ad copy and taglines are
rewritten by Claude for a more natural, brand-specific voice. Any failure
(no key, no network, bad JSON) silently falls back to the template output.
"""
import json
import os

import requests

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.getenv("CAMPAIGNCRAFT_LLM_MODEL", "claude-sonnet-5-5")


def available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def enhance_copy(brief: dict, draft: dict, timeout: int = 40):
    """Return {'tagline': str, 'ads': {channel: [{'headline','body'}...]}} or None."""
    if not available():
        return None
    channels = [c["channel"] for c in draft["channels"] if c["ads"]]
    prompt = (
        "You are a senior performance-marketing copywriter. Rewrite the draft campaign copy so it sounds "
        "natural, specific and on-brand. Keep headlines under 40 characters and bodies under 180.\n\n"
        f"Brief: {json.dumps(brief)}\n\nDraft tagline: {draft['tagline']}\n"
        f"Channels needing ads: {channels}\n\n"
        'Reply with ONLY JSON: {"tagline": str, "ads": {"<channel>": [{"headline": str, "body": str}, '
        '{"headline": str, "body": str}]}}'
    )
    try:
        r = requests.post(
            API_URL,
            headers={
                "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={"model": MODEL, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]},
            timeout=timeout,
        )
        r.raise_for_status()
        text = r.json()["content"][0]["text"]
        start, end = text.find("{"), text.rfind("}")
        return json.loads(text[start:end + 1])
    except Exception:
        return None
