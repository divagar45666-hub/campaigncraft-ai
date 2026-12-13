"""Shared domain constants used by the data generator, the ML model and the app."""

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Per-platform behaviour used to synthesise the training dataset and as sensible
# defaults when building schedules.
#   base  : baseline engagement rate (%)
#   peak  : hour of day (0-23) with the best audience attention
#   peak2 : optional secondary peak
#   types : post formats available on the platform -> format multiplier
#   tags  : recommended hashtag range
#   cap   : recommended caption length (characters)
#   wd    : weekday multipliers Mon..Sun
#   freq  : default posts per week
PLATFORMS = {
    "Instagram": {
        "base": 4.6, "peak": 19, "peak2": 12,
        "types": {"reel": 1.55, "carousel": 1.30, "image": 1.00, "story_poll": 0.90},
        "tags": (3, 6), "cap": 140,
        "wd": [0.95, 1.00, 1.08, 1.00, 0.95, 0.92, 1.08],
        "freq": 4, "emoji": 0.10, "cpm": 180, "scale": 1.0,
    },
    "LinkedIn": {
        "base": 3.1, "peak": 9, "peak2": 17,
        "types": {"text": 0.85, "image": 1.00, "carousel": 1.35, "poll": 1.15, "video": 1.25},
        "tags": (1, 3), "cap": 220,
        "wd": [0.98, 1.15, 1.18, 1.12, 0.92, 0.55, 0.50],
        "freq": 3, "emoji": -0.05, "cpm": 600, "scale": 0.7,
    },
    "Facebook": {
        "base": 2.3, "peak": 13, "peak2": 20,
        "types": {"image": 1.00, "video": 1.35, "text": 0.75, "poll": 1.00},
        "tags": (0, 2), "cap": 110,
        "wd": [0.95, 0.98, 1.00, 1.02, 1.00, 1.05, 1.08],
        "freq": 3, "emoji": 0.08, "cpm": 150, "scale": 0.8,
    },
    "X": {
        "base": 1.9, "peak": 12, "peak2": 20,
        "types": {"text": 0.90, "image": 1.00, "poll": 1.20, "video": 1.30},
        "tags": (0, 2), "cap": 90,
        "wd": [1.05, 1.08, 1.08, 1.05, 0.98, 0.85, 0.85],
        "freq": 5, "emoji": 0.05, "cpm": 200, "scale": 0.6,
    },
    "YouTube Shorts": {
        "base": 5.2, "peak": 18, "peak2": 13,
        "types": {"short_video": 1.40, "community_post": 0.70},
        "tags": (1, 4), "cap": 80,
        "wd": [0.92, 0.95, 0.98, 1.00, 1.05, 1.12, 1.12],
        "freq": 2, "emoji": 0.06, "cpm": 120, "scale": 1.6,
    },
}

TONES = ["professional", "friendly", "bold", "inspirational"]
AUDIENCES = ["gen_z", "millennials", "professionals", "parents", "small_business"]
GOALS = ["awareness", "leads", "sales", "engagement"]
CHANNELS = list(PLATFORMS) + ["Email"]

AUDIENCE_LABELS = {
    "gen_z": "Gen Z (18-25)",
    "millennials": "Millennials (26-40)",
    "professionals": "Working professionals",
    "parents": "Parents & families",
    "small_business": "Small-business owners",
}

TONE_FIT = {
    "Instagram": {"professional": 0.90, "friendly": 1.10, "bold": 1.08, "inspirational": 1.04},
    "LinkedIn": {"professional": 1.08, "friendly": 0.98, "bold": 0.95, "inspirational": 1.10},
    "Facebook": {"professional": 0.92, "friendly": 1.10, "bold": 0.98, "inspirational": 1.05},
    "X": {"professional": 0.90, "friendly": 1.00, "bold": 1.12, "inspirational": 0.98},
    "YouTube Shorts": {"professional": 0.88, "friendly": 1.08, "bold": 1.10, "inspirational": 1.00},
}

AUD_FIT = {
    "Instagram": {"gen_z": 1.15, "millennials": 1.10, "professionals": 0.92, "parents": 1.00, "small_business": 0.95},
    "LinkedIn": {"gen_z": 0.85, "millennials": 1.00, "professionals": 1.15, "parents": 0.90, "small_business": 1.08},
    "Facebook": {"gen_z": 0.80, "millennials": 1.00, "professionals": 0.95, "parents": 1.15, "small_business": 1.05},
    "X": {"gen_z": 1.08, "millennials": 1.05, "professionals": 1.00, "parents": 0.85, "small_business": 0.95},
    "YouTube Shorts": {"gen_z": 1.20, "millennials": 1.05, "professionals": 0.85, "parents": 0.95, "small_business": 0.90},
}

FEATURES = [
    "platform", "post_type", "tone", "audience",
    "weekday", "hour", "caption_len", "hashtags",
    "has_cta", "has_emoji", "paid_boost",
]
CATEGORICAL = ["platform", "post_type", "tone", "audience"]
NUMERIC = [f for f in FEATURES if f not in CATEGORICAL]
