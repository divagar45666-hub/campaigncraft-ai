"""Generate the synthetic social-media post performance dataset.

Real brand analytics are private, so CampaignCraft AI ships with a synthetic
dataset whose structure mirrors what Meta / LinkedIn / X / YouTube export
(platform, format, time of posting, caption traits, impressions, engagements,
clicks, conversions). Behaviour is based on widely reported industry patterns
(e.g. short video > static image, LinkedIn peaks Tue-Thu mornings) plus noise.

Usage:  python -m ml.generate_data
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from core.constants import AUD_FIT, AUDIENCES, PLATFORMS, TONE_FIT, TONES

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "social_posts.csv"


def _circ(a: float, b: float) -> float:
    d = abs(a - b)
    return min(d, 24 - d)


def hour_mult(platform: str, hour: int) -> float:
    cfg = PLATFORMS[platform]
    m = np.exp(-(_circ(hour, cfg["peak"]) / 4.0) ** 2)
    if cfg.get("peak2") is not None:
        m = max(m, 0.8 * np.exp(-(_circ(hour, cfg["peak2"]) / 3.0) ** 2))
    return 0.45 + 0.65 * m


def true_engagement(row, rng=None) -> float:
    """Ground-truth engagement-rate (%) generating process (before noise)."""
    cfg = PLATFORMS[row["platform"]]
    lo, hi = cfg["tags"]
    ideal_tags = (lo + hi) / 2
    cap = np.exp(-((row["caption_len"] - cfg["cap"]) / (cfg["cap"] * 0.7)) ** 2)
    cap_mult = 0.90 + 0.25 * cap
    tag_dist = 0 if lo <= row["hashtags"] <= hi else min(abs(row["hashtags"] - ideal_tags), 6)
    tag_mult = 1.06 - 0.045 * tag_dist
    er = (
        cfg["base"]
        * cfg["types"][row["post_type"]]
        * cfg["wd"][row["weekday"]]
        * hour_mult(row["platform"], row["hour"])
        * cap_mult
        * tag_mult
        * (1 + 0.14 * row["has_cta"])
        * (1 + cfg["emoji"] * row["has_emoji"])
        * TONE_FIT[row["platform"]][row["tone"]]
        * AUD_FIT[row["platform"]][row["audience"]]
        * (1 + 0.25 * row["paid_boost"])
    )
    return er


def build(n: int = 6000, seed: int = 42, days: int = 180) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    plats = list(PLATFORMS)
    plat_p = np.array([0.28, 0.20, 0.20, 0.17, 0.15])

    hour_w = np.array([0.2] * 6 + [1.0] * 18)
    hour_w = hour_w / hour_w.sum()

    rows = []
    for _ in range(n):
        p = rng.choice(plats, p=plat_p)
        cfg = PLATFORMS[p]
        types = list(cfg["types"])
        d = start + timedelta(days=int(rng.integers(0, days)))
        t_progress = (d - start).days / days
        row = {
            "date": d,
            "platform": p,
            "post_type": rng.choice(types),
            "tone": rng.choice(TONES),
            "audience": rng.choice(AUDIENCES),
            "weekday": d.weekday(),
            "hour": int(rng.choice(24, p=hour_w)),
            "caption_len": int(np.clip(rng.normal(cfg["cap"], 70), 20, 400)),
            "hashtags": int(rng.integers(0, 11)),
            "has_cta": int(rng.random() < 0.5),
            "has_emoji": int(rng.random() < 0.6),
            "paid_boost": int(rng.random() < 0.2),
        }
        er = true_engagement(row) * (1 + 0.15 * t_progress) * rng.lognormal(0, 0.18)
        er = float(np.clip(er, 0.1, 25))
        impressions = rng.lognormal(np.log(5000 * cfg["scale"]), 0.5) * (1.8 if row["paid_boost"] else 1.0)
        impressions = int(impressions)
        engagements = int(impressions * er / 100)
        clicks = int(impressions * (er / 100) * 0.25 * rng.lognormal(0, 0.25))
        conv_rate = (0.025 + 0.015 * row["has_cta"]) * rng.lognormal(0, 0.3)
        conversions = int(clicks * conv_rate)
        row.update(
            engagement_rate=round(er, 3),
            impressions=impressions,
            engagements=engagements,
            clicks=clicks,
            conversions=conversions,
        )
        rows.append(row)
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def main():
    df = build()
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"Wrote {len(df)} rows to {OUT}")
    print(df.groupby("platform").engagement_rate.mean().round(2))


if __name__ == "__main__":
    main()
