"""Create the diagrams/charts embedded in the documentation (docs/figures/*.png).

Usage:  python -m tools.make_figures
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split

from core.constants import FEATURES
from ml.train import make_pipeline

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

INDIGO, TEAL, AMBER, ROSE, INK, MUTED = "#4f46e5", "#0d9488", "#f59e0b", "#e11d48", "#0f172a", "#64748b"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#cbd5e1", "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})


def box(ax, x, y, w, h, text, fc="#eef2ff", ec=INDIGO, fs=9, bold=False, dashed=False, color=INK):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=1.4,
                       ls="--" if dashed else "-")
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, color=MUTED, dashed=False):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13, lw=1.4, color=color,
                                 ls="--" if dashed else "-"))


def architecture():
    fig, ax = plt.subplots(figsize=(11, 6.4))
    ax.set_xlim(0, 11.6); ax.set_ylim(0, 6.6); ax.axis("off")
    for y, t in [(5.77, "PRESENTATION"), (4.42, "API"), (3.02, "SERVICES"), (1.07, "DATA &\nMODEL")]:
        ax.text(0.1, y, t, fontsize=8.5, color=MUTED, fontweight="bold", va="center")
    ax.text(6.5, 6.45, "Browser  ·  HTML + CSS + vanilla JS  ·  dependency-free SVG charts", ha="center", fontsize=8.5, color=MUTED)
    # presentation
    names = ["Analytics\nDashboard", "Campaign\nGenerator", "Content\nPlanner", "Engagement\nPredictor", "Saved\nCampaigns"]
    for i, n in enumerate(names):
        box(ax, 1.6 + i * 2.0, 5.35, 1.85, 0.85, n, fc="#e0e7ff", fs=9, bold=True)
        arrow(ax, 1.6 + i * 2.0 + 0.925, 5.35, 1.6 + i * 2.0 + 0.925, 4.82)
    # api
    box(ax, 1.6, 4.05, 9.85, 0.75, "Flask REST API    /api/analytics    /api/campaign    /api/planner    /api/predict    /api/campaigns",
        fc="#ccfbf1", ec=TEAL, fs=9.5, bold=True)
    # services
    sv = ["Campaign\nEngine", "Content\nPlanner", "Analytics\nEngine", "Prediction &\nWhat-if", "Copy engine\n(templates)"]
    for i, n in enumerate(sv):
        cx = 1.6 + i * 1.62
        box(ax, cx, 2.55, 1.45, 0.95, n, fc="#fef3c7", ec=AMBER, fs=8.8, bold=True)
        arrow(ax, cx + 0.725, 4.05, cx + 0.725, 3.52)
        ax.plot([cx + 0.725, cx + 0.725], [2.55, 2.12], color=MUTED, lw=1.4)
    box(ax, 9.75, 2.55, 1.7, 0.95, "LLM adapter\n(optional)", fc="#ffffff", ec=ROSE, fs=8.8, bold=True, dashed=True)
    arrow(ax, 10.6, 4.05, 10.6, 3.52, color=ROSE, dashed=True)
    # bus to data layer
    ax.plot([2.325, 8.805], [2.12, 2.12], color=MUTED, lw=1.4)
    dm = ["Post-performance\ndataset (CSV)\n6,000 rows", "Gradient Boosting\npipeline (.joblib)", "Model metrics\n(JSON)", "SQLite\nsaved campaigns"]
    for i, t in enumerate(dm):
        x = 1.6 + i * 2.0
        box(ax, x, 0.55, 1.85, 1.05, t, fc="#f1f5f9", ec="#94a3b8", fs=8.8)
        arrow(ax, x + 0.925, 2.12, x + 0.925, 1.62)
    box(ax, 9.75, 0.55, 1.7, 1.05, "Claude API\n(external,\noptional)", fc="#ffffff", ec=ROSE, fs=8.8, dashed=True, color=ROSE)
    arrow(ax, 10.6, 2.55, 10.6, 1.62, color=ROSE, dashed=True)
    fig.savefig(OUT / "architecture.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def ml_pipeline():
    fig, ax = plt.subplots(figsize=(10, 2.7))
    ax.set_xlim(0, 10.3); ax.set_ylim(0, 2.7); ax.axis("off")
    steps = ["1. Generate /\nload dataset\n(6,000 posts)", "2. Encode\none-hot +\nstandardise", "3. 5-fold CV on\nRidge, RF, GB\n(log target)",
             "4. Pick best\n(Gradient\nBoosting)", "5. Evaluate on\n20% hold-out\n+ permutation\nimportance", "6. Retrain on\nall data and\nsave .joblib"]
    w, gap = 1.45, 0.25
    for i, s in enumerate(steps):
        x = 0.1 + i * (w + gap)
        box(ax, x, 0.5, w, 1.5, s, fc="#eef2ff" if i != 3 else "#ccfbf1", ec=INDIGO if i != 3 else TEAL, fs=8.6)
        if i < len(steps) - 1:
            arrow(ax, x + w + 0.02, 1.25, x + w + gap - 0.02, 1.25)
    fig.savefig(OUT / "ml_pipeline.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def model_results(metrics):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw={"width_ratios": [1, 1.15]})
    names = [c["model"].replace(" Regression", "") for c in metrics["comparison"]]
    x = np.arange(len(names)); w = 0.36
    cv = [c["cv_r2"] for c in metrics["comparison"]]; te = [c["test_r2"] for c in metrics["comparison"]]
    r1 = a.bar(x - w / 2, cv, w, color=INDIGO, label="5-fold CV R²")
    r2 = a.bar(x + w / 2, te, w, color=TEAL, label="Hold-out R²")
    for r in list(r1) + list(r2):
        a.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.01, f"{r.get_height():.2f}", ha="center", fontsize=8.5)
    a.set_xticks(x); a.set_xticklabels(names, fontsize=9); a.set_ylim(0, 1.18); a.set_ylabel("R²")
    a.set_title("Model comparison", fontsize=11, fontweight="bold", loc="left"); a.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=2)
    fi = metrics["feature_importance"][::-1]
    labels = {"platform": "Platform", "post_type": "Post format", "hour": "Posting hour", "weekday": "Weekday", "audience": "Audience",
              "tone": "Tone", "caption_len": "Caption length", "hashtags": "Hashtag count", "has_cta": "Call-to-action",
              "has_emoji": "Emoji use", "paid_boost": "Paid boost"}
    vals = [f["importance"] for f in fi]
    b.barh([labels[f["feature"]] for f in fi], vals, color=INDIGO)
    for i, v in enumerate(vals):
        b.text(v + 0.005, i, f"{v:.3f}", va="center", fontsize=8)
    b.set_title("Permutation feature importance (drop in R²)", fontsize=11, fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "model_results.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def pred_vs_actual(df):
    X, y = df[FEATURES], df["engagement_rate"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=7)
    pipe = make_pipeline(GradientBoostingRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.9, random_state=7)).fit(X_tr, y_tr)
    p = pipe.predict(X_te)
    r2 = r2_score(y_te, p)
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    ax.scatter(y_te, p, s=9, alpha=0.35, color=INDIGO, edgecolors="none")
    lim = [0, min(max(y_te.max(), p.max()), 20)]
    ax.plot(lim, lim, color=ROSE, lw=1.5, ls="--", label="Perfect prediction")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("Actual engagement rate (%)"); ax.set_ylabel("Predicted engagement rate (%)")
    ax.set_title(f"Held-out test set (n={len(y_te):,}), R² = {r2:.3f}", fontsize=10.5, fontweight="bold", loc="left")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "pred_vs_actual.png", dpi=170, facecolor="white")
    plt.close(fig)
    return r2


def dataset_overview(df):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.6))
    counts = df.platform.value_counts()
    a.bar(counts.index, counts.values, color=[INDIGO, TEAL, AMBER, ROSE, "#64748b"][: len(counts)])
    for i, v in enumerate(counts.values):
        a.text(i, v + 15, f"{v:,}", ha="center", fontsize=8.5)
    a.set_title("Posts per platform", fontsize=11, fontweight="bold", loc="left"); a.tick_params(axis="x", labelsize=8.5)
    b.hist(df.engagement_rate.clip(upper=20), bins=40, color=INDIGO, alpha=0.85)
    med = df.engagement_rate.median()
    b.axvline(med, color=ROSE, ls="--", lw=1.5); b.text(med + 0.3, b.get_ylim()[1] * 0.9, f"median {med:.2f}%", color=ROSE, fontsize=9)
    b.set_title("Engagement-rate distribution (%)", fontsize=11, fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "dataset_overview.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    metrics = json.loads((ROOT / "models" / "metrics.json").read_text())
    df = pd.read_csv(ROOT / "data" / "social_posts.csv")
    architecture(); ml_pipeline(); model_results(metrics); dataset_overview(df)
    r2 = pred_vs_actual(df)
    print("figures done; recomputed hold-out R2 =", round(r2, 4), "| metrics.json:", metrics["test_r2"])


if __name__ == "__main__":
    main()
