"""Run with:  pytest -q   (from the project root)"""
import json

import pytest

from app import app
from core import analytics, campaign, db, planner
from core.constants import PLATFORMS
from core.ml_model import get_model

BRIEF = {"brand": "GreenLeaf", "industry": "organic skincare", "product": "GlowSerum",
         "usp": "visible glow in 14 days", "offer": "20% off", "audience": "millennials", "goal": "sales",
         "tone": "friendly", "budget": 100000, "weeks": 4, "channels": ["Instagram", "Facebook", "Email"]}


@pytest.fixture(autouse=True)
def _temp_db(tmp_path, monkeypatch):
    """Keep test campaigns out of the real data/app.db."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_model_ranks_formats_sensibly():
    m = get_model()
    base = dict(platform="Instagram", tone="friendly", audience="millennials", weekday=2, hour=19,
                caption_len=140, hashtags=4, has_cta=1, has_emoji=1, paid_boost=0)
    reel = m.predict_one(post_type="reel", **base)
    image = m.predict_one(post_type="image", **base)
    assert reel > image
    assert m.predict_one(post_type="reel", **{**base, "hour": 3}) < reel      # 3 AM is worse than 7 PM


def test_campaign_budget_sums_to_budget():
    res = campaign.generate(BRIEF, use_llm=False)["result"]
    assert abs(sum(c["budget_pct"] for c in res["channels"]) - 100) < 0.5
    assert 0 <= res["score"] <= 100
    assert all(c["ads"] for c in res["channels"] if c["channel"] != "Email")


def test_campaign_input_is_sanitised():
    out = campaign.generate({"goal": "nonsense", "channels": ["Myspace"], "budget": "-5"}, use_llm=False)
    assert out["brief"]["goal"] == "awareness" and out["brief"]["channels"]


def test_planner_respects_window_and_platforms():
    plan = planner.build_plan({**BRIEF, "channels": ["LinkedIn", "X"]}, days=14)
    assert plan["posts"] and {p["platform"] for p in plan["posts"]} <= {"LinkedIn", "X"}
    assert all(plan["start"] <= p["date"] <= plan["end"] for p in plan["posts"])
    assert all(len(p["caption"]) <= PLATFORMS[p["platform"]]["cap"] + 60 for p in plan["posts"])


def test_db_roundtrip(tmp_path):
    p = tmp_path / "t.db"
    out = campaign.generate(BRIEF, use_llm=False)
    cid = db.save_campaign(out["brief"], out["result"], path=p)
    assert db.get_campaign(cid, path=p)["brand"] == "GreenLeaf"
    assert db.list_campaigns(path=p)[0]["id"] == cid


def test_analytics_shape():
    o = analytics.overview()
    assert len(o["heatmap"]["values"]) == 7 and o["by_platform"] and o["insights"]


def test_api_endpoints(client):
    assert client.get("/api/health").get_json()["status"] == "ok"
    assert client.get("/api/analytics").status_code == 200
    r = client.post("/api/predict", json={"platform": "X", "post_type": "poll", "tone": "bold", "audience": "gen_z",
                                          "weekday": 1, "hour": 12, "caption_len": 90, "hashtags": 1,
                                          "has_cta": True, "has_emoji": False, "paid_boost": False})
    assert r.status_code == 200 and r.get_json()["predicted_er"] > 0
    bad = client.post("/api/predict", json={"platform": "Myspace"})
    assert bad.status_code == 400
    for page in ["/", "/campaign", "/planner", "/predictor", "/history"]:
        assert client.get(page).status_code == 200


# ---------------------------------------------------------------- input-validation regressions
@pytest.mark.parametrize("body", [[1, 2], "text", 5, {"budget": "inf"}, {"budget": "nan"}, {"weeks": "abc"}])
def test_campaign_rejects_bad_input_without_500(client, body):
    r = client.post("/api/campaign", json=body)
    assert r.status_code == 400 and "error" in r.get_json()


def test_planner_rejects_non_object(client):
    assert client.post("/api/planner", json=[1]).status_code == 400


def test_predict_validates_ranges(client):
    ok = dict(platform="Instagram", post_type="reel", tone="friendly", audience="gen_z", weekday=2, hour=19,
              caption_len=140, hashtags=4, has_cta=1, has_emoji=1, paid_boost=0)
    assert client.post("/api/predict", json=ok).status_code == 200
    for bad in ({"hour": 99}, {"weekday": -1}, {"caption_len": -5}, {"hashtags": 999}):
        assert client.post("/api/predict", json={**ok, **bad}).status_code == 400


def test_huge_budget_is_capped_and_text_truncated():
    b = campaign.normalise_brief({"budget": 1e30, "brand": "x" * 5000})
    assert b["budget"] == campaign.MAX_BUDGET and len(b["brand"]) == campaign.MAX_TEXT


def test_unknown_routes_return_404(client):
    assert client.get("/nope").status_code == 404
    assert client.get("/api/nope").get_json()["error"] == "Not found"
