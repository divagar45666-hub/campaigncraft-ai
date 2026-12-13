# Architecture

```
Browser (vanilla JS + SVG charts)
        │  fetch JSON
        ▼
Flask app (app.py) ── pages + REST API, input validation
        │
        ├── core/campaign.py   brief → campaign (templates + ML decisions)
        ├── core/planner.py    brief → dated content calendar
        ├── core/analytics.py  dashboard aggregates from the dataset
        ├── core/content.py    template copy engine (taglines, captions, hashtags)
        ├── core/llm.py        optional Claude copy polishing (falls back silently)
        ├── core/db.py         SQLite persistence (data/app.db, git-ignored)
        └── core/ml_model.py   loads the model, predicts, builds weekday×hour×format grids, what-if search
                 ▲
                 │ joblib
        ml/generate_data.py → data/social_posts.csv → ml/train.py → models/engagement_model.joblib + metrics.json
```

## Data flow: generating a campaign

1. `POST /api/campaign` → `normalise_brief` validates and clamps input (finite budget, capped text, allowed channels).
2. For each social channel the model scores every weekday × hour × format on that platform; the top formats and slots are kept.
3. Budget weight = `goal_weight × sqrt(baseline_ER / platform_base_ER)`, normalised to 100%.
4. Expected outcomes use CPM-based reach × predicted baseline ER, with click and conversion rates from the dataset (assumptions, labelled as estimates).
5. Score = percentile of the average typical-posting prediction within the historical engagement distribution.
6. If `ANTHROPIC_API_KEY` is set, Claude rewrites taglines/ads; any failure keeps the template copy.
7. The result is stored in SQLite and returned as JSON.

## Design choices

- **Offline-first:** the whole app runs without network or API keys.
- **No CDN:** charts are hand-written SVG, so the demo works on an isolated network.
- **Graceful model loading:** if the bundled pickle is incompatible with the installed scikit-learn, it is retrained from the bundled dataset.
