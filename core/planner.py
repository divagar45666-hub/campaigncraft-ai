"""Social Media Content Planner: builds a posting calendar whose time slots and
formats are chosen by the engagement model, then writes captions/hashtags."""
from datetime import date, timedelta

from core import content
from core.campaign import normalise_brief
from core.constants import PLATFORMS, WEEKDAYS
from core.ml_model import default_traits, fmt_hour, get_model

INTENSITY = {"light": 0.6, "standard": 1.0, "heavy": 1.5}


def build_plan(raw: dict, days: int = 14, intensity: str = "standard", start: date | None = None) -> dict:
    brief = normalise_brief(raw)
    model = get_model()
    start = start or (date.today() + timedelta(days=1))
    days = int(min(max(days, 7), 35))
    mult = INTENSITY.get(intensity, 1.0)
    social = [c for c in brief["channels"] if c in PLATFORMS]
    if not social:
        social = ["Instagram", "LinkedIn"]

    schedule = {}      # platform -> {weekday: [(hour, type, pred), ...]}
    for ch in social:
        cfg = PLATFORMS[ch]
        grid = model.grid(ch, brief["tone"], brief["audience"])
        type_rank = list(grid.groupby("post_type").pred.mean().sort_values(ascending=False).index[:3])
        best = grid.loc[grid.groupby(["weekday", "post_type"]).pred.idxmax()]
        per_day = {}
        for wd in range(7):
            d = best[best.weekday == wd]
            per_day[wd] = {r.post_type: (int(r.hour), float(r.pred)) for r in d.itertuples()}
        score_by_wd = {wd: max(v for _, v in per_day[wd].values()) for wd in per_day}
        k = max(1, min(6, round(cfg["freq"] * mult)))
        chosen = sorted(sorted(score_by_wd, key=lambda w: -score_by_wd[w])[:k])
        schedule[ch] = {"days": chosen, "types": type_rank, "per_day": per_day, "count": 0}

    order = content.PILLAR_ORDER[brief["goal"]]
    ctas = content.CTA_BY_GOAL[brief["goal"]]
    posts, counter = [], 0
    for i in range(days):
        d = start + timedelta(days=i)
        for ch in social:
            s = schedule[ch]
            if d.weekday() not in s["days"]:
                continue
            ptype = s["types"][s["count"] % len(s["types"])]
            hour, _ = s["per_day"][d.weekday()][ptype]
            pillar = order[counter % len(order)]
            cfg = PLATFORMS[ch]
            traits = default_traits(ch)
            cap = content.caption(brief, pillar, ch, ctas[counter % len(ctas)], bool(traits["has_emoji"]), max_len=cfg["cap"] + 60)
            tags = content.hashtags(brief, traits["hashtags"], ch)
            pred = model.predict_one(
                platform=ch, post_type=ptype, tone=brief["tone"], audience=brief["audience"],
                weekday=d.weekday(), hour=hour, caption_len=len(cap), hashtags=len(tags),
                has_cta=1, has_emoji=traits["has_emoji"], paid_boost=0,
            )
            posts.append({
                "id": len(posts) + 1, "date": d.isoformat(), "weekday": WEEKDAYS[d.weekday()], "time": fmt_hour(hour),
                "hour": hour, "platform": ch, "format": ptype.replace("_", " "),
                "pillar": content.PILLAR_LABELS[pillar], "caption": cap, "hashtags": tags,
                "predicted_er": round(pred, 2),
            })
            s["count"] += 1
            counter += 1

    posts.sort(key=lambda p: (p["date"], p["hour"]))
    for n, p in enumerate(posts, 1):
        p["id"] = n
    summary = []
    for ch in social:
        mine = [p for p in posts if p["platform"] == ch]
        summary.append({
            "platform": ch, "posts": len(mine),
            "avg_er": round(sum(p["predicted_er"] for p in mine) / len(mine), 2) if mine else 0,
            "best_days": [WEEKDAYS[w] for w in schedule[ch]["days"]],
            "formats": [t.replace("_", " ") for t in schedule[ch]["types"]],
        })
    return {
        "start": start.isoformat(), "end": (start + timedelta(days=days - 1)).isoformat(), "days": days,
        "posts": posts, "summary": summary,
        "avg_er": round(sum(p["predicted_er"] for p in posts) / len(posts), 2) if posts else 0,
    }
