"""Copywriting building blocks (template engine) shared by the campaign
generator and the social content planner."""
import re

from core.constants import AUDIENCE_LABELS

CTA_BY_GOAL = {
    "awareness": ["Discover more", "See how it works", "Follow for more"],
    "leads": ["Get your free demo", "Book a quick call", "Download the free guide"],
    "sales": ["Shop now", "Claim your offer", "Order today"],
    "engagement": ["Tell us what you think", "Join the conversation", "Vote and share"],
}

TAGLINES = {
    "professional": "{product}: {usp}, delivered by {brand}.",
    "friendly": "Meet {product} - {usp}, made easy.",
    "bold": "Stop settling. {product} brings {usp}.",
    "inspirational": "Build what's next with {product}.",
}

HOOKS = {
    "educate": {
        "professional": "A practical insight for {aud}:",
        "friendly": "Quick tip for {aud} 👇",
        "bold": "Most {aud} get this wrong.",
        "inspirational": "Small steps create big change.",
    },
    "proof": {
        "professional": "Results speak louder than promises.",
        "friendly": "Look what our customers are saying!",
        "bold": "Proof, not hype.",
        "inspirational": "Every success story starts with one decision.",
    },
    "offer": {
        "professional": "An exclusive opportunity from {brand}.",
        "friendly": "Something special just for you 🎁",
        "bold": "This won't last. Move now.",
        "inspirational": "Your next chapter starts today.",
    },
    "behind_the_scenes": {
        "professional": "A look inside how {brand} works.",
        "friendly": "Peek behind the curtain 👀",
        "bold": "No filters. This is how we build.",
        "inspirational": "Great products are built by great people.",
    },
    "community": {
        "professional": "We'd value your perspective.",
        "friendly": "We want to hear from YOU 💬",
        "bold": "Pick a side. Defend it.",
        "inspirational": "Together we go further.",
    },
}

BODIES = {
    "educate": "{product} helps by offering {usp}. Here is the one thing {aud} should do first.",
    "proof": "{product} is helping {aud} get real results with {usp}.",
    "offer": "{usp} - and right now {offer}.",
    "behind_the_scenes": "Meet the team and the thinking behind {product}: {usp}.",
    "community": "What is the biggest challenge you face when it comes to {topic}?",
}

PILLAR_ORDER = {
    "awareness": ["educate", "behind_the_scenes", "community", "proof", "offer"],
    "leads": ["educate", "proof", "offer", "community", "behind_the_scenes"],
    "sales": ["offer", "proof", "educate", "community", "behind_the_scenes"],
    "engagement": ["community", "behind_the_scenes", "educate", "proof", "offer"],
}

PILLAR_LABELS = {
    "educate": "Educate",
    "proof": "Social proof",
    "offer": "Offer",
    "behind_the_scenes": "Behind the scenes",
    "community": "Community",
}


def aud_label(aud: str) -> str:
    return AUDIENCE_LABELS.get(aud, aud).split(" (")[0].lower()


def clean(text: str, fallback: str) -> str:
    text = (text or "").strip().rstrip(".")
    return text if text else fallback


def fill(template: str, brief: dict) -> str:
    usp = clean(brief.get("usp"), "a smarter way to grow")
    text = template.format(
        brand=brief["brand"], product=brief["product"], usp=usp[0].lower() + usp[1:],
        aud=aud_label(brief["audience"]),
        offer=clean(brief.get("offer"), "you can get started with no risk"),
        topic=brief.get("industry") or brief["product"],
    )
    return text[0].upper() + text[1:] if text else text


def hashtags(brief: dict, count: int, platform: str) -> list:
    words = re.findall(r"[A-Za-z0-9]+", f"{brief.get('industry', '')} {brief['product']} {brief['brand']}")
    tags = []
    for w in words:
        t = "#" + w.capitalize() if len(w) > 2 else ""
        if t and t not in tags:
            tags.append(t)
    generic = {"Instagram": ["#SmallBusiness", "#Growth", "#Trending"], "LinkedIn": ["#Marketing", "#Innovation"],
               "Facebook": ["#Community"], "X": ["#Growth"], "YouTube Shorts": ["#Shorts", "#HowTo"]}
    for g in generic.get(platform, []):
        if g not in tags:
            tags.append(g)
    return tags[:max(count, 0)]


def caption(brief: dict, pillar: str, platform: str, cta: str, emoji: bool, max_len: int | None = None) -> str:
    tone = brief["tone"]
    hook = fill(HOOKS[pillar][tone], brief)
    body = fill(BODIES[pillar], brief)
    text = f"{hook} {body} {cta}."
    if not emoji:
        text = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]\s?", "", text).replace("  ", " ").strip()
    if max_len and len(text) > max_len:
        text = text[: max_len - 1].rsplit(" ", 1)[0] + "…"
    return text
