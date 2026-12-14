# CampaignCraft AI

**AI-powered marketing autopilot for growing businesses.**
Hackathon entry for **Problem Statement 02: AI-Powered Business Growth & Marketing Automation Platform**.

Describe your business once and get a complete campaign: strategy, channel plan, A/B ad copy, email sequence, budget split, a ready-to-post content calendar and predicted performance. A machine-learning model decides posting days, hours, formats and budget weights.

![Dashboard](docs/screenshots/01_dashboard.png)

## Features

| Module | What it does |
|---|---|
| **Campaign Generator** | Brief in, campaign out: tagline, messaging pillars, per-channel plan, A/B ad variants, email sequence, ML-weighted budget split, timeline, expected outcomes, 0-100 strength score |
| **Content Planner** | 7/14/28-day calendar with ML-chosen days, hours and formats, plus captions and hashtags |
| **Engagement Predictor** | Live engagement prediction for a single post with ranked what-if improvements |
| **Analytics Dashboard** | KPIs, weekly trend, channel/format performance, funnel, posting-time heat map, feature importance |
| **Saved Campaigns** | SQLite history of generated campaigns |
| **Claude copy polishing (optional)** | With `ANTHROPIC_API_KEY` set, Claude rewrites the tagline and ad copy; otherwise the offline template engine is used |

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/divagar45666-hub/campaigncraft-ai.git
cd campaigncraft-ai
pip install -r requirements.txt
python -m ml.generate_data     # (optional) regenerate the synthetic dataset, seed 42
python -m ml.train             # (optional) retrain the model; a trained model is already bundled
python app.py                  # open http://127.0.0.1:5000
pytest -q                      # 17 tests
```

If the bundled model cannot be loaded (for example a different scikit-learn version), the app retrains it automatically from the bundled dataset on first start.

Optional: `export ANTHROPIC_API_KEY=...` enables Claude copy polishing (`CAMPAIGNCRAFT_LLM_MODEL` overrides the model name).

## Screenshots

| | |
|---|---|
| ![Campaign form](docs/screenshots/03_campaign_form.png) | ![Campaign strategy](docs/screenshots/04_campaign_strategy.png) |
| ![Channel plans](docs/screenshots/05_campaign_channels.png) | ![Content planner](docs/screenshots/06_content_planner.png) |
| ![Predictor](docs/screenshots/07_engagement_predictor.png) | ![Saved campaigns](docs/screenshots/08_saved_campaigns.png) |

## The ML model

- **Task:** predict a post's engagement rate from platform, format, tone, audience, weekday, hour, caption length, hashtags, CTA, emoji and paid boost.
- **Model:** Gradient Boosting on log engagement rate, chosen over Ridge and Random Forest by 5-fold cross-validation. The shipped model is retrained on all data after evaluation.
- **Hold-out results (1,200 rows):** R² 0.8595, MAE 0.6974 percentage points, MAPE 18.68%.
- **Campaign score:** percentile of the plan's *typical-posting* predicted engagement among the 6,000 historical posts.
- **Budget weight:** `goal_weight × sqrt(baseline_ER / platform_base_ER)`, normalised across channels.

### Honest limitations

- **The dataset is synthetic** (6,000 posts, 180 days, 5 platforms, seed 42). Metrics show the model recovers the structure built into that data, not accuracy for a real brand. To use real data, export posts to `data/social_posts.csv` with the same columns and run `python -m ml.train`.
- Claude copy polishing has not been run against the live API; only the offline fallback path is tested.
- **Not implemented:** lead scoring / CRM, automated follow-up sending, live platform APIs, publishing. These are listed as future work.
- Expected-outcome figures (reach, clicks, conversions) are conservative model-based estimates using assumed CPMs and click/conversion rates taken from the synthetic dataset, not guarantees.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | status, model name, R², LLM flag |
| GET | `/api/analytics` | dashboard data |
| POST | `/api/campaign` | generate and save a campaign |
| GET | `/api/campaigns`, `/api/campaigns/<id>` | saved campaign list / detail |
| POST | `/api/planner` | content calendar |
| POST | `/api/predict` | single-post engagement prediction |

Invalid input returns HTTP 400 with `{"error": ...}`.

## Project layout

```
app.py                 Flask app + REST API
core/                  campaign, planner, analytics, ml_model, content, llm, db, constants
ml/                    generate_data.py, train.py
models/                trained model + metrics.json
data/                  synthetic dataset
templates/, static/    UI (vanilla JS, dependency-free SVG charts, no CDN)
tests/                 pytest suite (17 tests)
tools/                 screenshot, figure and documentation generators
docs/                  full documentation (DOCX), figures, screenshots
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design and [docs/CampaignCraft_AI_Documentation.docx](docs/CampaignCraft_AI_Documentation.docx) for the full submission document.

## Rebuilding docs and screenshots

```bash
python -m tools.make_figures && python -m tools.make_docs     # DOCX
python app.py &  python tools/capture_screenshots.py          # screenshots (needs Playwright + Chrome/Chromium)
```

## License

MIT, see [LICENSE](LICENSE).
