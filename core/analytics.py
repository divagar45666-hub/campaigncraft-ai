"""Business analytics computed from the post-performance dataset."""
from functools import lru_cache

import pandas as pd

from core.constants import PLATFORMS, WEEKDAYS
from core.ml_model import DATA_PATH, load_metrics

BLOCKS = [(6, 9, "6-9"), (9, 12, "9-12"), (12, 15, "12-15"), (15, 18, "15-18"), (18, 21, "18-21"), (21, 24, "21-24")]


@lru_cache(maxsize=1)
def load() -> pd.DataFrame:
    return pd.read_csv(DATA_PATH, parse_dates=["date"])


def _er(d: pd.DataFrame) -> float:
    imp = d.impressions.sum()
    return round(float(d.engagements.sum() / imp * 100), 2) if imp else 0.0


def _delta(cur: float, prev: float) -> float:
    return round((cur - prev) / prev * 100, 1) if prev else 0.0


def baselines() -> dict:
    df = load()
    return {
        "ctr": float(df.clicks.sum() / df.impressions.sum()),
        "cvr": float(df.conversions.sum() / max(df.clicks.sum(), 1)),
        "median_er": float(df.engagement_rate.median()),
    }


def overview() -> dict:
    df = load()
    end = df.date.max()
    cur = df[df.date > end - pd.Timedelta(days=30)]
    prev = df[(df.date <= end - pd.Timedelta(days=30)) & (df.date > end - pd.Timedelta(days=60))]

    def kpi(key, c, p):
        return {"value": c, "delta": _delta(c, p)}

    kpis = {
        "impressions": kpi("impressions", int(cur.impressions.sum()), int(prev.impressions.sum())),
        "engagement_rate": kpi("er", _er(cur), _er(prev)),
        "clicks": kpi("clicks", int(cur.clicks.sum()), int(prev.clicks.sum())),
        "conversions": kpi("conversions", int(cur.conversions.sum()), int(prev.conversions.sum())),
        "posts": kpi("posts", int(len(cur)), int(len(prev))),
    }

    wk = df.assign(week=df.date.dt.to_period("W-SUN").dt.start_time)
    weekly = []
    for w, g in wk.groupby("week"):
        weekly.append({"week": w.strftime("%d %b"), "er": _er(g), "conversions": int(g.conversions.sum()),
                       "impressions": int(g.impressions.sum())})
    weekly = weekly[-16:]

    by_platform = []
    for p, g in df.groupby("platform"):
        by_platform.append({"platform": p, "er": _er(g), "impressions": int(g.impressions.sum()),
                            "clicks": int(g.clicks.sum()), "conversions": int(g.conversions.sum()), "posts": int(len(g))})
    by_platform.sort(key=lambda d: -d["er"])

    combo = []
    for (p, t), g in df.groupby(["platform", "post_type"]):
        if len(g) >= 30:
            combo.append({"label": f"{p} · {t.replace('_', ' ')}", "er": _er(g), "posts": int(len(g))})
    combo.sort(key=lambda d: -d["er"])

    tones = [{"tone": t, "er": _er(g)} for t, g in df.groupby("tone")]
    tones.sort(key=lambda d: -d["er"])

    # weekday x time-block heat map (impression-weighted ER)
    heat = []
    for wd in range(7):
        row = []
        for lo, hi, _ in BLOCKS:
            g = df[(df.weekday == wd) & (df.hour >= lo) & (df.hour < hi)]
            row.append(_er(g) if len(g) else 0.0)
        heat.append(row)

    funnel = [
        {"stage": "Impressions", "value": int(df.impressions.sum())},
        {"stage": "Engagements", "value": int(df.engagements.sum())},
        {"stage": "Clicks", "value": int(df.clicks.sum())},
        {"stage": "Conversions", "value": int(df.conversions.sum())},
    ]

    cta = {"with_cta": _er(df[df.has_cta == 1]), "without_cta": _er(df[df.has_cta == 0])}
    m = load_metrics()
    return {
        "period_end": end.strftime("%d %b %Y"),
        "kpis": kpis,
        "weekly": weekly,
        "by_platform": by_platform,
        "top_formats": combo[:8],
        "tones": tones,
        "heatmap": {"days": WEEKDAYS, "blocks": [b[2] for b in BLOCKS], "values": heat},
        "funnel": funnel,
        "cta_effect": cta,
        "model": {
            "name": m.get("best_model"), "r2": m.get("test_r2"), "mae": m.get("test_mae"),
            "importance": m.get("feature_importance", [])[:6],
        },
        "insights": _insights(by_platform, combo, cta, heat),
    }


def _insights(by_platform, combo, cta, heat) -> list:
    out = []
    if by_platform:
        top = by_platform[0]
        out.append(f"{top['platform']} delivers the highest engagement rate ({top['er']}%) across all channels.")
    if combo:
        out.append(f"Best-performing format: {combo[0]['label']} at {combo[0]['er']}% engagement.")
    if cta["without_cta"]:
        lift = (cta["with_cta"] - cta["without_cta"]) / cta["without_cta"] * 100
        out.append(f"Posts with a call-to-action earn {lift:.0f}% higher engagement than posts without one.")
    best = max(((v, d, b) for d, row in enumerate(heat) for b, v in enumerate(row)), key=lambda t: t[0])
    out.append(f"Strongest posting window overall: {WEEKDAYS[best[1]]} {BLOCKS[best[2]][2]}h ({best[0]}% engagement).")
    return out
