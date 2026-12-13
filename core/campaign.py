"""AI Marketing Campaign Generator.

Combines a template-based copy engine (optionally upgraded by an LLM, see llm.py)
with the trained engagement model, which decides formats, posting slots and
budget allocation per channel.
"""
from core import analytics, content, llm
from core.constants import AUDIENCE_LABELS, CHANNELS, GOALS, PLATFORMS, TONES, WEEKDAYS
from core.ml_model import default_traits, fmt_hour, get_model

# Relative budget weight of each channel per campaign goal (before ML adjustment).
CHANNEL_WEIGHT = {
    "awareness":  {"Instagram": 3, "LinkedIn": 1.5, "Facebook": 2.5, "X": 1.5, "YouTube Shorts": 3, "Email": 0.5},
    "leads":      {"Instagram": 1.5, "LinkedIn": 3.5, "Facebook": 2, "X": 1, "YouTube Shorts": 1.5, "Email": 2.5},
    "sales":      {"Instagram": 3, "LinkedIn": 1.5, "Facebook": 3, "X": 0.8, "YouTube Shorts": 2, "Email": 2.5},
    "engagement": {"Instagram": 3, "LinkedIn": 1.5, "Facebook": 2, "X": 2.5, "YouTube Shorts": 2.5, "Email": 0.5},
}

CHANNEL_IDEAS = {
    "Instagram": ["Short Reel showing {product} in 15 seconds", "Carousel: 5 mistakes {aud} make (and the fix)",
                  "Story poll to collect questions for a live Q&A"],
    "LinkedIn": ["Carousel breaking down a customer result", "Founder post: why we built {product}",
                 "Poll on the biggest challenge facing {aud}"],
    "Facebook": ["Short demo video with captions", "Customer story photo post with testimonial",
                 "Community question to spark comments"],
    "X": ["Thread: 5 lessons from building {product}", "Quick poll for {aud}", "Short clip with a bold one-liner"],
    "YouTube Shorts": ["30-second how-to using {product}", "Myth vs fact Short", "Day-in-the-life featuring {product}"],
    "Email": ["Welcome email introducing {brand}", "Value email with a practical tip", "Offer email with a deadline"],
}


MAX_TEXT = 200          # longest accepted free-text field (characters)
MAX_BUDGET = 1e9        # sanity cap so absurd values cannot overflow the estimates


def _text(raw: dict, key: str, default: str = "") -> str:
    return str(raw.get(key) or default).strip()[:MAX_TEXT]


def _num(value, default: float) -> float:
    """float() that rejects NaN/inf instead of letting them crash later."""
    x = float(value if value not in (None, "") else default)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("number must be finite")
    return x


def normalise_brief(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise TypeError("request body must be a JSON object")
    brief = {
        "brand": _text(raw, "brand", "Your Brand"),
        "industry": _text(raw, "industry"),
        "product": _text(raw, "product", "our product"),
        "usp": _text(raw, "usp"),
        "offer": _text(raw, "offer"),
        "audience": raw.get("audience") if raw.get("audience") in AUDIENCE_LABELS else "millennials",
        "goal": raw.get("goal") if raw.get("goal") in GOALS else "awareness",
        "tone": raw.get("tone") if raw.get("tone") in TONES else "friendly",
        "budget": min(max(_num(raw.get("budget"), 50000), 1000.0), MAX_BUDGET),
        "weeks": int(min(max(int(_num(raw.get("weeks"), 4)), 1), 12)),
    }
    chans = [c for c in (raw.get("channels") or []) if c in CHANNELS]
    brief["channels"] = chans or ["Instagram", "LinkedIn", "Facebook"]
    return brief


def _ad_variants(brief: dict, channel: str, tagline: str) -> list:
    ctas = content.CTA_BY_GOAL[brief["goal"]]
    usp = brief["usp"] or "a smarter way to grow"
    aud = content.aud_label(brief["audience"])
    offer = brief["offer"] or "see the difference in your first week"
    limit = 90 if channel == "X" else 180
    angle = {
        "Instagram": f"{tagline} See it in action 👀",
        "LinkedIn": f"Built for {aud}: {usp}. {tagline}",
        "Facebook": f"{tagline} Loved by {aud} - {offer}.",
        "X": tagline,
        "YouTube Shorts": f"Watch how {brief['product']} delivers {usp} in 30 seconds.",
    }.get(channel, tagline)
    a = {"variant": "A", "headline": f"{brief['product']}: {usp}"[:40], "body": angle[:limit], "cta": ctas[0]}
    b = {"variant": "B", "headline": (brief["offer"] or f"{brief['brand']} {brief['goal']} offer").capitalize()[:40],
         "body": f"{brief['product']} for {aud} - {usp}. {offer.capitalize()}."[:limit],
         "cta": ctas[1] if len(ctas) > 1 else ctas[0]}
    return [a, b]


def _email_sequence(brief: dict) -> list:
    ctas = content.CTA_BY_GOAL[brief["goal"]]
    return [
        {"day": 1, "subject": f"Welcome to {brief['brand']} 👋", "preview": f"Here is what {brief['product']} can do for you",
         "outline": "Warm intro, one-line value proposition, single CTA.", "cta": ctas[0]},
        {"day": 4, "subject": f"How {content.aud_label(brief['audience'])} get more from {brief['product']}",
         "preview": "One practical tip you can use today", "outline": "Educational tip + customer proof point.", "cta": ctas[-1]},
        {"day": 8, "subject": "Your offer ends soon", "preview": brief["offer"] or "A last reminder before it closes",
         "outline": "Offer recap, urgency, FAQ handling, strong CTA.", "cta": ctas[1] if len(ctas) > 1 else ctas[0]},
    ]


def _phases(weeks: int) -> list:
    if weeks == 1:
        cuts = [(1, 1, "Launch & optimise")]
    else:
        teaser = 1
        optimise = max(1, round(weeks * 0.25))
        launch = max(1, round(weeks * 0.25))
        sustain = max(weeks - teaser - launch - optimise, 0)
        cuts, start = [], 1
        for name, length in [("Teaser", teaser), ("Launch", launch), ("Sustain", sustain), ("Optimise", optimise)]:
            if length > 0:
                cuts.append((start, start + length - 1, name))
                start += length
    goals = {
        "Teaser": "Build curiosity and grow the warm audience.",
        "Launch": "Announce the offer on every channel with paid boosts.",
        "Sustain": "Keep momentum with proof, education and community content.",
        "Optimise": "Double down on winning formats; cut the weakest ones.",
        "Launch & optimise": "Launch and optimise daily on the best-performing slots.",
    }
    return [{"weeks": f"Week {a}" if a == b else f"Weeks {a}-{b}", "phase": n, "focus": goals[n]} for a, b, n in cuts]


def generate(raw: dict, use_llm: bool = True) -> dict:
    brief = normalise_brief(raw)
    model = get_model()
    base = analytics.baselines()
    ctas = content.CTA_BY_GOAL[brief["goal"]]

    usp = (brief["usp"] or "a smarter way to grow").rstrip(".")
    tagline = content.TAGLINES[brief["tone"]].format(brand=brief["brand"], product=brief["product"], usp=usp.lower())
    pillars_goal = content.PILLAR_ORDER[brief["goal"]][:4]
    pillars = [{"name": content.PILLAR_LABELS[p], "message": content.fill(content.BODIES[p], brief)} for p in pillars_goal]

    # ---- per-channel plan driven by the ML model --------------------------------
    channels, weights = [], {}
    for ch in brief["channels"]:
        if ch == "Email":
            weights[ch] = CHANNEL_WEIGHT[brief["goal"]][ch]
            channels.append({
                "channel": "Email", "predicted_er": None, "formats": ["3-email nurture sequence"],
                "cadence": "3 emails over 8 days", "slots": [], "ideas": [content.fill(i, brief) for i in CHANNEL_IDEAS["Email"]],
                "ads": [], "sequence": _email_sequence(brief),
            })
            continue
        cfg = PLATFORMS[ch]
        grid = model.grid(ch, brief["tone"], brief["audience"])
        by_type = grid.groupby("post_type").pred.mean().sort_values(ascending=False)
        top_types = list(by_type.index[:2])
        best_rows = grid.sort_values("pred", ascending=False)
        slots, seen = [], set()
        for _, r in best_rows.iterrows():
            key = (int(r.weekday), r.post_type)
            if key in seen:
                continue
            seen.add(key)
            slots.append({"day": WEEKDAYS[int(r.weekday)], "time": fmt_hour(int(r.hour)),
                          "format": r.post_type.replace("_", " "), "predicted_er": round(float(r.pred), 2)})
            if len(slots) == 3:
                break
        pred_er = float(best_rows.head(20).pred.mean())            # best slots, ideal traits (upside)
        typical = grid[(grid.hour >= 7) & (grid.hour <= 22)]
        baseline_er = float(typical.pred.mean())                   # typical daytime posting (conservative)
        tiers = 1.3 if brief["budget"] >= 100000 else 1.0 if brief["budget"] >= 30000 else 0.7
        cadence = max(1, round(cfg["freq"] * tiers))
        weights[ch] = CHANNEL_WEIGHT[brief["goal"]][ch] * (baseline_er / cfg["base"]) ** 0.5
        channels.append({
            "channel": ch, "predicted_er": round(pred_er, 2), "baseline_er": round(baseline_er, 2),
            "formats": [t.replace("_", " ") for t in top_types], "cadence": f"{cadence} posts / week",
            "slots": slots, "ideas": [content.fill(i, brief) for i in CHANNEL_IDEAS[ch]],
            "ads": _ad_variants(brief, ch, tagline), "sequence": [],
        })

    # ---- budget split & expected outcomes ---------------------------------------
    total_w = sum(weights.values()) or 1
    paid_er_vals, tot = [], {"impressions": 0, "engagements": 0, "clicks": 0, "conversions": 0}
    for c in channels:
        share = weights[c["channel"]] / total_w
        c["budget_pct"] = round(share * 100, 1)
        c["budget"] = int(round(brief["budget"] * share, -2))
        if c["channel"] == "Email":
            # Assumption: roughly ₹0.5 per email sent (tooling + list cost); 22% open rate, 3% click rate.
            c["est_reach"] = int(c["budget"] / 0.5)
            clicks = int(c["est_reach"] * 0.03)
            c["est_engagements"] = int(c["est_reach"] * 0.22)
        else:
            c["est_reach"] = int(c["budget"] / PLATFORMS[c["channel"]]["cpm"] * 1000)
            c["est_engagements"] = int(c["est_reach"] * c["baseline_er"] / 100)   # conservative estimate
            clicks = int(c["est_reach"] * base["ctr"])
            paid_er_vals.append(c["baseline_er"])
        c["est_clicks"] = clicks
        c["est_conversions"] = int(clicks * base["cvr"])
        for k, v in (("impressions", c["est_reach"]), ("engagements", c["est_engagements"]),
                     ("clicks", c["est_clicks"]), ("conversions", c["est_conversions"])):
            tot[k] += v

    avg_er = sum(paid_er_vals) / len(paid_er_vals) if paid_er_vals else 0.0
    score = int(round(model.percentile(avg_er))) if paid_er_vals else 50

    kpi_names = {
        "awareness": ["Reach", "Impressions", "Engagement rate", "Follower growth"],
        "leads": ["Click-through rate", "Leads captured", "Cost per lead", "Landing-page conversion"],
        "sales": ["Conversions", "ROAS", "Customer acquisition cost", "Cart conversion rate"],
        "engagement": ["Engagement rate", "Comments & shares", "Saves", "Community growth"],
    }[brief["goal"]]
    cost_per_conv = round(brief["budget"] / tot["conversions"]) if tot["conversions"] else None

    result = {
        "name": f"{brief['brand']} · {brief['goal'].title()} Campaign",
        "tagline": tagline,
        "big_idea": f"Position {brief['product']} as the obvious choice for {content.aud_label(brief['audience'])} "
                    f"who want {usp.lower()}, using a {brief['tone']} voice across {len(channels)} channels.",
        "pillars": pillars,
        "channels": channels,
        "cta_options": ctas,
        "phases": _phases(brief["weeks"]),
        "kpis": {"focus": kpi_names, "totals": tot, "cost_per_conversion": cost_per_conv,
                 "avg_predicted_er": round(avg_er, 2)},
        "score": score,
        "score_note": f"Expected engagement for this audience and tone ({avg_er:.2f}%) beats {score}% of the "
                      f"{len(model.reference):,} historical posts. Using the recommended slots and formats lifts it further."
                      if paid_er_vals else "Email-only plan: no social engagement prediction.",
        "llm_enhanced": False,
    }

    if use_llm and llm.available():
        enhanced = llm.enhance_copy(brief, result)
        if enhanced:
            result["tagline"] = enhanced.get("tagline", result["tagline"])
            for c in result["channels"]:
                ads = enhanced.get("ads", {}).get(c["channel"])
                if ads and c["ads"]:
                    for old, new in zip(c["ads"], ads):
                        old["headline"] = new.get("headline", old["headline"])
                        old["body"] = new.get("body", old["body"])
            result["llm_enhanced"] = True
    return {"brief": brief, "result": result}
