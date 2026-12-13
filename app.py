"""CampaignCraft AI - Flask application entry point.

Run:  python app.py      (http://127.0.0.1:5000)
"""
from datetime import date

from flask import Flask, jsonify, render_template, request

from core import analytics, campaign, db, llm, planner
from core.constants import (AUDIENCE_LABELS, AUDIENCES, CHANNELS, GOALS, PLATFORMS, TONES, WEEKDAYS)
from core.ml_model import default_traits, get_model, load_metrics

app = Flask(__name__)


def ctx(page: str, **extra):
    return dict(page=page, llm_on=llm.available(), **extra)


# ---------------------------------------------------------------- pages
@app.get("/")
def dashboard():
    return render_template("dashboard.html", **ctx("dashboard"))


@app.get("/campaign")
def campaign_page():
    return render_template("campaign.html", **ctx(
        "campaign", channels=CHANNELS, goals=GOALS, tones=TONES, audiences=AUDIENCE_LABELS))


@app.get("/planner")
def planner_page():
    return render_template("planner.html", **ctx(
        "planner", channels=[c for c in CHANNELS if c in PLATFORMS], tones=TONES, goals=GOALS,
        audiences=AUDIENCE_LABELS, weekdays=WEEKDAYS))


@app.get("/predictor")
def predictor_page():
    types = {p: list(cfg["types"]) for p, cfg in PLATFORMS.items()}
    defaults = {p: default_traits(p) for p in PLATFORMS}
    return render_template("predictor.html", **ctx(
        "predictor", platforms=list(PLATFORMS), types=types, defaults=defaults, tones=TONES,
        audiences=AUDIENCE_LABELS, weekdays=WEEKDAYS))


@app.get("/history")
def history_page():
    return render_template("history.html", **ctx("history"))


# ---------------------------------------------------------------- API
@app.get("/api/health")
def health():
    m = load_metrics()
    return jsonify(status="ok", model=m.get("best_model"), r2=m.get("test_r2"), llm_enabled=llm.available(),
                   date=date.today().isoformat())


@app.get("/api/analytics")
def api_analytics():
    return jsonify(analytics.overview())


@app.post("/api/campaign")
def api_campaign():
    raw = request.get_json(force=True, silent=True) or {}
    try:
        out = campaign.generate(raw)
    except (ValueError, TypeError, OverflowError) as exc:
        return jsonify(error=f"Invalid input: {exc}"), 400
    cid = db.save_campaign(out["brief"], out["result"])
    return jsonify(id=cid, **out)


@app.get("/api/campaigns")
def api_campaigns():
    return jsonify(db.list_campaigns())


@app.get("/api/campaigns/<int:cid>")
def api_campaign_get(cid):
    row = db.get_campaign(cid)
    if not row:
        return jsonify(error="Campaign not found"), 404
    return jsonify(row)


@app.post("/api/planner")
def api_planner():
    raw = request.get_json(force=True, silent=True) or {}
    try:
        if not isinstance(raw, dict):
            raise TypeError("request body must be a JSON object")
        plan = planner.build_plan(raw, days=int(raw.get("days") or 14), intensity=raw.get("intensity") or "standard")
    except (ValueError, TypeError, OverflowError) as exc:
        return jsonify(error=f"Invalid input: {exc}"), 400
    return jsonify(plan)


@app.post("/api/predict")
def api_predict():
    d = request.get_json(force=True, silent=True) or {}
    try:
        if not isinstance(d, dict):
            raise TypeError("request body must be a JSON object")
        f = {
            "platform": d["platform"], "post_type": d["post_type"], "tone": d["tone"], "audience": d["audience"],
            "weekday": int(d["weekday"]), "hour": int(d["hour"]), "caption_len": int(d["caption_len"]),
            "hashtags": int(d["hashtags"]), "has_cta": int(bool(d.get("has_cta"))),
            "has_emoji": int(bool(d.get("has_emoji"))), "paid_boost": int(bool(d.get("paid_boost"))),
        }
        if f["platform"] not in PLATFORMS or f["post_type"] not in PLATFORMS[f["platform"]]["types"]:
            raise ValueError("unknown platform or format")
        if f["tone"] not in TONES or f["audience"] not in AUDIENCES:
            raise ValueError("unknown tone or audience")
        if not (0 <= f["weekday"] <= 6 and 0 <= f["hour"] <= 23):
            raise ValueError("weekday must be 0-6 and hour 0-23")
        if not (0 <= f["caption_len"] <= 2200 and 0 <= f["hashtags"] <= 30):
            raise ValueError("caption_len must be 0-2200 and hashtags 0-30")
    except (KeyError, ValueError, TypeError) as exc:
        return jsonify(error=f"Invalid input: {exc}"), 400
    model = get_model()
    pred = model.predict_one(**f)
    platform_avg = float(model.grid(f["platform"], f["tone"], f["audience"]).pred.mean())
    return jsonify(
        predicted_er=round(pred, 2), percentile=round(model.percentile(pred)),
        platform_typical=round(platform_avg, 2), suggestions=model.suggest(f),
        label=("Excellent" if pred >= model.reference[int(len(model.reference) * 0.8)] else
               "Good" if pred >= model.reference[int(len(model.reference) * 0.5)] else "Needs work"),
    )


@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"):
        return jsonify(error="Not found"), 404
    return render_template("404.html", **ctx("")), 404


@app.errorhandler(500)
def server_error(_):
    return jsonify(error="Internal server error"), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
