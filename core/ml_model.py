"""Thin wrapper around the trained engagement model + what-if utilities."""
import json
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from core.constants import FEATURES, PLATFORMS, TONES, WEEKDAYS

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "engagement_model.joblib"
METRICS_PATH = ROOT / "models" / "metrics.json"
DATA_PATH = ROOT / "data" / "social_posts.csv"


def fmt_hour(h: int) -> str:
    suffix = "AM" if h < 12 else "PM"
    return f"{(h % 12) or 12} {suffix}"


def default_traits(platform: str) -> dict:
    cfg = PLATFORMS[platform]
    lo, hi = cfg["tags"]
    return {
        "caption_len": cfg["cap"],
        "hashtags": round((lo + hi) / 2),
        "has_cta": 1,
        "has_emoji": 0 if cfg["emoji"] < 0 else 1,
        "paid_boost": 0,
    }


class EngagementModel:
    def __init__(self, path: Path = MODEL_PATH):
        try:
            self.pipe = joblib.load(path)
        except Exception:
            # Missing file or a model pickled with an incompatible scikit-learn version:
            # retrain from the bundled dataset instead of crashing.
            from ml import train
            train.main()
            self.pipe = joblib.load(path)
        self._ref = None

    # ---- reference distribution -------------------------------------------------
    @property
    def reference(self) -> np.ndarray:
        if self._ref is None:
            self._ref = np.sort(pd.read_csv(DATA_PATH, usecols=["engagement_rate"]).engagement_rate.values)
        return self._ref

    def percentile(self, er: float) -> float:
        return float(np.searchsorted(self.reference, er) / len(self.reference) * 100)

    # ---- prediction -------------------------------------------------------------
    def predict(self, rows: list) -> np.ndarray:
        return self.pipe.predict(pd.DataFrame(rows)[FEATURES])

    def predict_one(self, **f) -> float:
        return float(self.predict([f])[0])

    def grid(self, platform: str, tone: str, audience: str, **overrides) -> pd.DataFrame:
        """Predicted ER for every weekday x hour x post type on one platform."""
        traits = {**default_traits(platform), **overrides}
        rows = [
            {"platform": platform, "post_type": t, "tone": tone, "audience": audience,
             "weekday": wd, "hour": h, **traits}
            for t in PLATFORMS[platform]["types"] for wd in range(7) for h in range(24)
        ]
        df = pd.DataFrame(rows)
        df["pred"] = self.predict(rows)
        return df

    # ---- what-if suggestions ----------------------------------------------------
    def suggest(self, f: dict, max_items: int = 4) -> list:
        base = self.predict_one(**f)
        cfg = PLATFORMS[f["platform"]]
        lo, hi = cfg["tags"]
        trials = []  # (label, changes)

        if not f["has_cta"]:
            trials.append(("Add a clear call-to-action", {"has_cta": 1}))
        if cfg["emoji"] > 0 and not f["has_emoji"]:
            trials.append(("Add one or two emojis", {"has_emoji": 1}))
        if cfg["emoji"] < 0 and f["has_emoji"]:
            trials.append(("Drop emojis - this audience prefers a clean look", {"has_emoji": 0}))
        ideal_tags = round((lo + hi) / 2)
        if f["hashtags"] != ideal_tags:
            trials.append((f"Use {ideal_tags} hashtag{'s' if ideal_tags != 1 else ''}", {"hashtags": ideal_tags}))
        if abs(f["caption_len"] - cfg["cap"]) > 25:
            trials.append((f"Aim for about {cfg['cap']} characters in the caption", {"caption_len": cfg["cap"]}))
        for h in range(24):
            if h != f["hour"]:
                trials.append((f"Post at {fmt_hour(h)} instead of {fmt_hour(f['hour'])}", {"hour": h}))
        for wd in range(7):
            if wd != f["weekday"]:
                trials.append((f"Post on {WEEKDAYS[wd]} instead of {WEEKDAYS[f['weekday']]}", {"weekday": wd}))
        for t in cfg["types"]:
            if t != f["post_type"]:
                trials.append((f"Switch format to {t.replace('_', ' ')}", {"post_type": t}))
        for tone in TONES:
            if tone != f["tone"]:
                trials.append((f"Use a {tone} tone", {"tone": tone}))

        preds = self.predict([{**f, **chg} for _, chg in trials])
        # keep only the best variant within each "family" (hour / weekday / format / tone)
        best_by_family = {}
        for (label, chg), p in zip(trials, preds):
            fam = next(iter(chg))
            if fam not in best_by_family or p > best_by_family[fam][1]:
                best_by_family[fam] = (label, float(p), chg)
        out = []
        for label, p, chg in best_by_family.values():
            uplift = (p - base) / base * 100
            if uplift >= 1.0:
                out.append({"label": label, "predicted": round(p, 2), "uplift_pct": round(uplift, 1), "change": chg})
        out.sort(key=lambda d: -d["uplift_pct"])
        return out[:max_items]


@lru_cache(maxsize=1)
def get_model() -> EngagementModel:
    return EngagementModel()


def load_metrics() -> dict:
    return json.loads(METRICS_PATH.read_text()) if METRICS_PATH.exists() else {}
