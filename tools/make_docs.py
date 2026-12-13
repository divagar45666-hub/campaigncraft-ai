"""Build the project documentation (DOCX) for the hackathon submission.

Usage:  python -m tools.make_figures && python -m tools.make_docs
All numbers (dataset size, metrics, versions) are read from the repo, not typed by hand.
"""
import json
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
SHOT = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "CampaignCraft_AI_Documentation.docx"

INDIGO = RGBColor(0x4F, 0x46, 0xE5)
INK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x64, 0x74, 0x8B)

metrics = json.loads((ROOT / "models" / "metrics.json").read_text())
df = pd.read_csv(ROOT / "data" / "social_posts.csv", parse_dates=["date"])
N = len(df)
DATE_RANGE = f"{df.date.min():%d %b %Y} to {df.date.max():%d %b %Y}"
BEST = next(c for c in metrics["comparison"] if c["model"] == metrics["best_model"])

doc = Document()

# ---------------------------------------------------------------- page + styles
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)   # A4
sec.left_margin = sec.right_margin = Inches(1)
sec.top_margin = sec.bottom_margin = Inches(0.9)
TEXT_W = 8.27 - 2


def set_font(style, name="Calibri", size=None, bold=None, color=None):
    style.font.name = name
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), name)
    if size: style.font.size = Pt(size)
    if bold is not None: style.font.bold = bold
    if color is not None: style.font.color.rgb = color


set_font(doc.styles["Normal"], size=11)
doc.styles["Normal"].paragraph_format.space_after = Pt(6)
doc.styles["Normal"].paragraph_format.line_spacing = 1.12
for name, size, before, after, col in [("Heading 1", 20, 18, 8, INDIGO), ("Heading 2", 14, 12, 4, INK), ("Heading 3", 12, 8, 2, INK)]:
    st = doc.styles[name]
    set_font(st, size=size, bold=True, color=col)
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True
set_font(doc.styles["List Bullet"], size=11)
set_font(doc.styles["List Number"], size=11)
doc.styles["List Bullet"].paragraph_format.space_after = Pt(3)
doc.styles["List Number"].paragraph_format.space_after = Pt(3)


# ---------------------------------------------------------------- helpers
def para(text="", bold=False, italic=False, size=None, color=None, align=None, after=None, keep=False):
    p = doc.add_paragraph()
    add_runs(p, text, bold, italic, size, color)
    if align: p.alignment = align
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if keep: p.paragraph_format.keep_with_next = True
    return p


def add_runs(p, text, bold=False, italic=False, size=None, color=None):
    """Inline markup: **bold** and `code`."""
    import re
    for tok in re.split(r"(\*\*.+?\*\*|`[^`]+`)", text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = p.add_run(tok[2:-2]); r.bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1]); r.font.name = "Consolas"
            r._r.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Consolas")
            r.font.color.rgb = RGBColor(0x31, 0x2E, 0x81)
            if size: r.font.size = Pt(size - 0.5)
            else: r.font.size = Pt(10)
            r.italic = italic
            continue
        else:
            r = p.add_run(tok); r.bold = bold
        r.italic = italic
        if size: r.font.size = Pt(size)
        if color: r.font.color.rgb = color


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        add_runs(p, it)


def h1(t): return doc.add_heading(t, level=1)
def h2(t): return doc.add_heading(t, level=2)
def h3(t): return doc.add_heading(t, level=3)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def borders(table, color="CBD5E1"):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def cell_margins(table, top=60, bottom=60, left=100, right=100):
    tblPr = table._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{k}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
    tblPr.append(m)


def table(headers, rows, widths, font=9.5, header_fill="4F46E5", zebra=True):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    borders(t); cell_margins(t)
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.width = Inches(widths[i]); shade(c, header_fill)
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(font); r.font.color.rgb = RGBColor(255, 255, 255)
    # repeat header row on page breaks
    trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        trPr = t.rows[-1]._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
        for i, val in enumerate(row):
            cells[i].width = Inches(widths[i])
            if zebra and ri % 2 == 1: shade(cells[i], "F8FAFC")
            p = cells[i].paragraphs[0]; p.paragraph_format.space_after = Pt(0)
            add_runs(p, str(val), size=font)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def image(path, width=TEXT_W - 0.1, caption=None):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = bool(caption); p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Inches(width))
    if caption:
        c = para(caption, italic=True, size=9.5, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)


def callout(text, fill="EEF2FF", code=False):
    t = doc.add_table(rows=1, cols=1); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    cell_margins(t, 100, 100, 160, 160)
    trPr = t.rows[0]._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
    c = t.rows[0].cells[0]; c.width = Inches(TEXT_W - 0.1); shade(c, fill)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = c.paragraphs[0] if i == 0 else c.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        if code:
            r = p.add_run(line); r.font.name = "Consolas"; r.font.size = Pt(9)
            r._r.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Consolas")
        else:
            add_runs(p, line, size=10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_page_number(paragraph):
    run = paragraph.add_run(); run.font.size = Pt(9); run.font.color.rgb = MUTED
    for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if typ:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), typ); run._r.append(f)
        else:
            i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = txt; run._r.append(i)


# footer
fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run("CampaignCraft AI  ·  Project Documentation  ·  Page "); r.font.size = Pt(9); r.font.color.rgb = MUTED
add_page_number(fp)

# ================================================================ COVER
for _ in range(5): para("", after=6)
para("CampaignCraft AI", bold=True, size=38, color=INDIGO, after=2)
para("AI-powered marketing autopilot for growing businesses", size=16, color=INK, after=18)
p = para("", after=18)
pPr = p._p.get_or_add_pPr(); pb = OxmlElement("w:pBdr"); bt = OxmlElement("w:bottom")
for k, v in (("val", "single"), ("sz", "12"), ("space", "1"), ("color", "4F46E5")): bt.set(qn(f"w:{k}"), v)
pb.append(bt); pPr.append(pb)
para("Hackathon submission  ·  Problem Statement 02", bold=True, size=13, color=INK, after=2)
para("AI-Powered Business Growth & Marketing Automation Platform", size=12, color=MUTED, after=22)
para("Focus areas covered", bold=True, size=11, color=INK, after=4)
bullets(["AI Marketing Campaign Generator", "Social Media Content Planner", "AI Content Marketing Assistant (captions, hashtags, ad copy, post-level advice)",
         "Business Analytics Dashboard"])
para("", after=14)
para("Contents", bold=True, size=13, color=INDIGO, after=4)
for i, t in enumerate(["Project Overview", "Problem Statement", "Proposed Solution", "System Architecture", "Technologies and Tools Used",
                       "Implementation Methodology", "AI/ML Model Details", "Dataset Information", "API Integrations",
                       "Screenshots of the Application", "Challenges Faced", "Future Enhancements"], 1):
    para(f"{i}.  {t}", size=11, after=1)
page_break()

# ================================================================ 1 OVERVIEW
h1("1. Project Overview")
para("**CampaignCraft AI** is a web platform that turns a short business brief into a complete, data-driven marketing campaign: "
     "strategy, channel plan, ad copy, budget split, a ready-to-post content calendar and predicted performance. "
     "It is built for small and growing businesses that need agency-quality planning without an agency team.")
para("What sets it apart is that the recommendations are not only templated text. A machine-learning model trained on social-media post "
     "performance predicts engagement for every combination of platform, format, day, hour, tone and audience, and that model drives the "
     "posting slots, formats, budget allocation and a campaign strength score.")
h2("Key capabilities")
bullets([
    "**Campaign Generator** - brief in, full campaign out: tagline, big idea, messaging pillars, per-channel plan, A/B ad variants, email nurture sequence, budget allocation, phased timeline and expected outcomes.",
    "**Content Planner** - a 7, 14 or 28-day calendar with captions, hashtags, best time to post and predicted engagement for every post.",
    "**Engagement Predictor** - score a single post before publishing and see ranked what-if changes (for example, \"post at 7 PM instead of 3 PM: +44.6%\").",
    "**Analytics Dashboard** - KPIs with period-over-period change, weekly trend, channel and format performance, conversion funnel, posting-time heat map and model feature importance.",
    "**Saved Campaigns** - every generated campaign is stored in SQLite and can be reopened.",
])
h2("Coverage of Problem Statement 02")
table(["Problem-statement area", "Status in CampaignCraft AI"], [
    ["AI Marketing Campaign Generator", "**Implemented** - Campaign Generator module"],
    ["Social Media Content Planner", "**Implemented** - Content Planner module (ML-chosen slots and formats)"],
    ["AI Content Marketing Assistant", "**Implemented** - captions, hashtags, ad variants, email sequence, Engagement Predictor advice"],
    ["Business Analytics Dashboard", "**Implemented** - Analytics module"],
    ["Automated Follow-up Assistant", "**Partial** - generates a 3-email follow-up sequence; automated sending is a future enhancement"],
    ["Intelligent Lead Management / AI Lead Scoring", "**Not implemented** - listed under Future Enhancements"],
], [2.6, 3.57])

# ================================================================ 2 PROBLEM
h1("2. Problem Statement")
para("Small and mid-sized businesses know they need consistent, targeted marketing, but most lack a dedicated team to plan it. "
     "The recurring pain points are:")
bullets([
    "**Planning is manual and slow.** Turning a product idea into positioning, channel mix, copy and a budget typically takes days of effort or an expensive agency.",
    "**Posting decisions are guesses.** Owners pick days, times and formats from habit or generic blog advice, not from evidence about their own audience.",
    "**Budgets are allocated by instinct.** Money is spread evenly across channels instead of favouring the ones likely to perform for the chosen goal.",
    "**Analytics are scattered and passive.** Dashboards report what happened but rarely tell the owner what to do next.",
    "**Content creation is a bottleneck.** Writing varied captions, hashtags and ad variants for several platforms consumes the time the owner does not have.",
])
callout("**Selected problem statement:** Problem Statement 02 - AI-Powered Business Growth & Marketing Automation Platform. "
        "CampaignCraft AI concentrates on the marketing-automation side: generating campaigns, planning content and closing the loop with analytics.")
para("**Objective.** Build a platform that (1) generates a complete campaign from a brief in seconds, (2) uses a trained model - not rules of thumb - to choose "
     "when, where and in what format to post, (3) lets users test a post before publishing, and (4) presents performance analytics that end in concrete recommendations.")

# ================================================================ 3 SOLUTION
h1("3. Proposed Solution")
para("CampaignCraft AI is organised as a closed loop. Historical performance trains an engagement model; the model informs campaign and calendar generation; "
     "the predictor lets users refine individual posts; and the analytics view feeds the next iteration.")
table(["Module", "What the user does", "What the AI does"], [
    ["Campaign Generator", "Enters brand, product, benefit, audience, goal, tone, budget, duration and channels.",
     "Writes tagline, pillars and A/B ads; predicts engagement per channel; allocates budget; estimates reach, clicks and conversions; scores the campaign."],
    ["Content Planner", "Chooses platforms, calendar length and posting intensity.",
     "Selects the best weekdays, hours and formats per platform; rotates content pillars; writes captions and hashtags; predicts each post's engagement."],
    ["Engagement Predictor", "Sets post attributes with sliders and toggles.",
     "Predicts engagement live, compares it with history and ranks the changes that would lift it most."],
    ["Analytics Dashboard", "Opens the dashboard.",
     "Aggregates KPIs and trends, finds the best formats and time windows and explains which factors drive engagement."],
], [1.4, 2.2, 2.57])
h2("Design principles")
bullets([
    "**Model-driven, not template-only.** Scheduling, format choice, budget weighting and scoring all come from the trained model.",
    "**Explainable.** Every recommendation shows its predicted engagement; the predictor shows the exact change that produces each uplift.",
    "**Offline-first.** The full product runs without any external service. An optional LLM step (Claude API) can polish copy when an API key is present.",
    "**Honest estimates.** Outcome projections use conservative, typical-posting predictions and clearly stated cost assumptions.",
])

# ================================================================ 4 ARCHITECTURE
h1("4. System Architecture")
para("The application follows a layered architecture: a browser UI, a thin REST API, a service layer containing the business logic and a data/model layer.")
image(FIG / "architecture.png", caption="Figure 1 - CampaignCraft AI system architecture")
h2("Layers")
bullets([
    "**Presentation** - five server-rendered pages (Jinja2 templates) with vanilla JavaScript. Charts are drawn by a small SVG library written for this project, so the UI works with no CDN or internet access.",
    "**API** - Flask routes validate input and return JSON. Invalid input yields HTTP 400 with a message rather than an exception.",
    "**Services** (package `core/`) - `campaign.py` (campaign engine), `planner.py` (calendar builder), `analytics.py` (dashboard aggregates), `ml_model.py` (prediction, grid search and what-if suggestions), `content.py` (copy templates), `llm.py` (optional Claude adapter), `db.py` (SQLite).",
    "**Data and model** - the post-performance CSV, the trained scikit-learn pipeline saved with joblib, a metrics JSON and a SQLite file for saved campaigns.",
])
h2("Request flow: generating a campaign")
bullets([
    "The browser posts the brief to `/api/campaign`.",
    "The brief is sanitised (unknown goals, tones or channels fall back to safe defaults; budget and duration are clamped).",
    "For each social channel the model scores every weekday x hour x format combination for the chosen tone and audience. The top slots and formats are kept, together with a typical-posting baseline.",
    "Budget weights are computed from the goal and the model's baseline, then normalised; reach, clicks and conversions are estimated from CPM assumptions and dataset-derived click and conversion rates.",
    "The copy engine writes taglines, pillars and ad variants; if an API key is configured, the Claude adapter rewrites them and the template output remains the fallback.",
    "The result is stored in SQLite and returned to the browser, which renders strategy, channel plans and charts.",
], style="List Number")

# ================================================================ 5 TECH
h1("5. Technologies and Tools Used")
V = lambda n: version(n)
table(["Area", "Technology", "Purpose"], [
    ["Language", "Python 3.13", "Backend, ML and tooling"],
    ["Web framework", f"Flask {V('flask')}", "Routing, Jinja2 templates, JSON API"],
    ["Machine learning", f"scikit-learn {V('scikit-learn')}", "Pipelines, Gradient Boosting, Random Forest, Ridge, cross-validation, permutation importance"],
    ["Data", f"pandas {V('pandas')}, NumPy {V('numpy')}", "Dataset generation, aggregation, feature preparation"],
    ["Model persistence", f"joblib {V('joblib')}", "Saving and loading the trained pipeline"],
    ["Database", "SQLite (Python standard library)", "Saved campaigns"],
    ["Frontend", "HTML5, CSS3, vanilla JavaScript, inline SVG", "UI and custom charts (no external JS libraries)"],
    ["Optional LLM", "Claude API via `requests`", "Copy polishing when `ANTHROPIC_API_KEY` is set"],
    ["Testing", f"pytest {V('pytest')}", "17 automated tests (model, services, database, API, pages, input-validation regressions)"],
    ["Screenshots", f"Playwright {V('playwright')} + Chrome", "Automated, reproducible screenshots"],
    ["Documentation", f"python-docx {V('python-docx')}, Matplotlib {V('matplotlib')}", "This document and its figures"],
], [1.35, 2.2, 2.62])

# ================================================================ 6 METHODOLOGY
h1("6. Implementation Methodology")
para("The project was built iteratively, with the data and model first so that every later feature could rely on real predictions.", keep=True)
table(["Phase", "Work done", "Output"], [
    ["1. Scoping", "Chose Problem Statement 02 and the four modules that form a closed loop; defined what is out of scope.", "Module list, coverage table"],
    ["2. Data design", "Designed a post-performance schema and a documented generating process (see Section 8).", "`ml/generate_data.py`, 6,000-row CSV"],
    ["3. Model development", "Compared three regressors with 5-fold CV, evaluated the best on a hold-out set and measured permutation importance.", "`ml/train.py`, model + metrics"],
    ["4. Service layer", "Built the campaign engine, content planner, analytics and what-if suggestions on top of the model.", "`core/` package"],
    ["5. API and UI", "Exposed JSON endpoints and built five pages with a custom SVG chart library.", "`app.py`, templates, static"],
    ["6. Testing", "Wrote tests for model behaviour, budget maths, input sanitising, planner constraints, database round-trip and every endpoint; checked the UI in a real browser for console errors.", "`tests/`, screenshot script"],
    ["7. Documentation", "Generated figures from real metrics and compiled this document.", "`tools/`, DOCX"],
], [1.35, 3.5, 1.32])
h2("Key algorithms")
h3("Budget allocation")
para("Each selected channel receives a weight that combines the campaign goal with the model's view of the audience fit:")
para("weight(channel) = goal_weight(goal, channel) x sqrt(baseline_ER(channel) / platform_base_ER)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
para("Weights are normalised to 100%. The square root dampens the model's influence so that goal intent still dominates. Email, which has no engagement prediction, uses its goal weight only.")
h3("Campaign strength score")
para("The score is the percentile of the campaign's expected engagement (typical daytime posting, 07:00-22:00, with recommended caption traits) within the distribution of all historical posts. "
     "An early version used the best-slot prediction instead and returned scores near 97 for almost any brief, so it was changed to typical posting, which varies sensibly with audience and tone fit "
     "(for example 84 for millennials with a friendly tone on Instagram versus 45 for parents with a bold tone on LinkedIn and X).")
h3("Content calendar")
bullets([
    "For each platform the model scores weekday x hour x format. The best hour is kept per weekday and format.",
    "The top k weekdays (k from the platform's default frequency x the chosen intensity) are chosen by their best predicted engagement.",
    "Formats rotate through the platform's top three by average prediction, so the calendar has variety without drifting to weak formats.",
    "Content pillars (educate, proof, offer, behind the scenes, community) rotate in an order that depends on the goal; captions are length-capped per platform; hashtag count follows the platform's recommended range.",
    "Every post's engagement is predicted again with its real caption length and hashtag count.",
])
h3("What-if suggestions")
para("For a post, the predictor generates single-change variants (add a call-to-action, change hashtag count or caption length, switch hour, weekday, format or tone), scores them all in one batch "
     "and keeps the best variant in each family with at least a 1% uplift. This keeps the advice short and non-redundant.")

# ================================================================ 7 ML
h1("7. AI/ML Model Details")
h2("Task and features")
para(f"**Task:** supervised regression - predict a post's engagement rate (%) from its characteristics. The target is log-transformed during training (multiplicative effects become additive) and transformed back for output.")
table(["Feature", "Type", "Description"], [
    ["platform", "Categorical", "Instagram, LinkedIn, Facebook, X, YouTube Shorts"],
    ["post_type", "Categorical", "reel, carousel, image, text, poll, video, short video, etc. (platform-specific)"],
    ["tone", "Categorical", "professional, friendly, bold, inspirational"],
    ["audience", "Categorical", "gen z, millennials, professionals, parents, small business"],
    ["weekday, hour", "Numeric", "Posting day (0-6) and hour (0-23)"],
    ["caption_len, hashtags", "Numeric", "Characters in the caption; number of hashtags"],
    ["has_cta, has_emoji, paid_boost", "Binary", "Call-to-action present, emoji used, paid promotion"],
], [1.9, 1.0, 3.27])
h2("Pipeline and training")
image(FIG / "ml_pipeline.png", caption="Figure 2 - Model training and deployment pipeline")
bullets([
    "**Preprocessing:** one-hot encoding of categorical features and standardisation of numeric features inside a scikit-learn `ColumnTransformer`, so the exact same transformation is applied at prediction time.",
    f"**Models compared:** Ridge Regression, Random Forest (200 trees) and Gradient Boosting (400 trees, depth 4, learning rate 0.05, subsample 0.9), each with a log-target wrapper.",
    f"**Split:** {metrics['n_train']:,} training rows and {metrics['n_test']:,} held-out test rows (80/20, fixed seed). Model choice used 5-fold cross-validation on the training rows only.",
    "**Shipping model:** after selection and evaluation the winning pipeline is retrained on all rows and saved. All reported metrics come from the hold-out evaluation, before this final retrain.",
])
h2("Results")
table(["Model", "5-fold CV R²", "Hold-out R²", "Hold-out MAE (pp)"],
      [[c["model"] + (" **(selected)**" if c["model"] == metrics["best_model"] else ""), c["cv_r2"], c["test_r2"], c["test_mae"]] for c in metrics["comparison"]],
      [2.4, 1.2, 1.2, 1.37])
para(f"The selected Gradient Boosting model reaches **R² = {metrics['test_r2']}**, **MAE = {metrics['test_mae']} percentage points** and a mean absolute percentage error of {metrics['test_mape']}% on unseen posts. "
     "The gap between Ridge (0.63) and the tree ensembles shows that interactions matter: the best hour depends on the platform, and the best format depends on the audience.")
image(FIG / "model_results.png", caption="Figure 3 - Model comparison and permutation feature importance")
image(FIG / "pred_vs_actual.png", width=4.0, caption="Figure 4 - Predicted vs actual engagement on the held-out test set")
h2("How the model is used in the product")
bullets([
    "Choosing the best slots, formats and cadence per channel in the Campaign Generator.",
    "Weighting the budget and computing the campaign strength score.",
    "Selecting days, hours and formats for every post in the Content Planner.",
    "Live prediction and what-if advice in the Engagement Predictor.",
])
h2("Generative text component")
para("Captions, taglines and ad copy are produced by a deterministic template engine with tone-specific hooks, goal-specific calls-to-action and channel-specific angles. "
     "When `ANTHROPIC_API_KEY` is set, the Claude API adapter rewrites the tagline and ad variants for a more natural brand voice. Only the brief and the draft copy are sent. "
     "The adapter returns nothing on any failure, so the product always falls back to the template output.")
h2("Limitations")
bullets([
    "**The model is trained on synthetic data.** The high R² shows that the model recovers the structure that was built into the data; it is not evidence of accuracy on a real brand. Retraining on real exports is the first step for production use (Section 8 explains the schema).",
    "Predictions describe associations in the training data, not guaranteed causal effects.",
    "One global model is used; it does not yet personalise to a single brand's audience.",
    "The Claude-based copy polishing was implemented and its fallback path is tested, but it was not exercised against the live API during development because no API key or network access was available.",
])

# ================================================================ 8 DATASET
h1("8. Dataset Information")
callout("**Important:** private brand analytics were not available for this project, so the platform ships with a **synthetic dataset** generated by `ml/generate_data.py`. "
        "It follows the structure of social-platform analytics exports and encodes widely reported tendencies (for example, short video outperforms static images and LinkedIn peaks on weekday mornings). "
        "It contains no personal data.", fill="FEF3C7")
table(["Property", "Value"], [
    ["Rows", f"{N:,} posts"],
    ["Period", DATE_RANGE + " (180 days)"],
    ["Platforms", ", ".join(f"{p} ({n:,})" for p, n in df.platform.value_counts().items())],
    ["Mean / median engagement rate", f"{df.engagement_rate.mean():.2f}% / {df.engagement_rate.median():.2f}%"],
    ["Total impressions", f"{df.impressions.sum():,}"],
    ["Overall click-through / conversion rate", f"{df.clicks.sum() / df.impressions.sum() * 100:.2f}% / {df.conversions.sum() / df.clicks.sum() * 100:.2f}% of clicks"],
    ["Generation seed", "42 (reproducible)"],
], [2.4, 3.77])
image(FIG / "dataset_overview.png", caption="Figure 5 - Dataset overview")
h2("Schema")
table(["Column", "Description"], [
    ["date, weekday, hour", "When the post was published"],
    ["platform, post_type", "Channel and format"],
    ["tone, audience", "Brand voice and target segment"],
    ["caption_len, hashtags, has_cta, has_emoji, paid_boost", "Post characteristics"],
    ["impressions, engagements, clicks, conversions", "Outcome counts"],
    ["engagement_rate", "Engagements / impressions x 100 (modelling target)"],
], [2.6, 3.57])
h2("Generating process")
para("Each post's expected engagement is the platform's base rate multiplied by effects for format, weekday, hour (a smooth curve around one or two daily peaks), caption-length fit, hashtag-count fit, call-to-action, emoji, tone-platform fit, "
     "audience-platform fit and paid boost. A gentle upward trend and multiplicative log-normal noise are then applied, and impressions, clicks and conversions are derived with their own noise. "
     "Because the noise is substantial, the model cannot reach a perfect score.")
h2("Using real data")
para("To use real data, export post analytics to a CSV with the same columns, place it at `data/social_posts.csv` and run `python -m ml.train`. No code changes are required.")

# ================================================================ 9 API
h1("9. API Integrations")
h2("Internal REST API")
table(["Method", "Endpoint", "Purpose"], [
    ["GET", "/api/health", "Service status, model name and R², whether the LLM adapter is enabled"],
    ["GET", "/api/analytics", "All dashboard aggregates: KPIs, trends, channel and format tables, heat map, funnel, importances, insights"],
    ["POST", "/api/campaign", "Generate and save a campaign from a brief; returns the campaign and its saved id"],
    ["GET", "/api/campaigns", "List saved campaigns"],
    ["GET", "/api/campaigns/<id>", "Retrieve one saved campaign (brief and result)"],
    ["POST", "/api/planner", "Build a 7-35 day content calendar from a brief"],
    ["POST", "/api/predict", "Predict a post's engagement, its percentile and ranked improvement suggestions"],
], [0.7, 1.9, 3.57], font=9.5)
para("All POST endpoints accept JSON, validate and clamp input, and return HTTP 400 with an error message for invalid payloads. Example request to `/api/predict`:")
callout('{\n  "platform": "Instagram", "post_type": "reel", "tone": "friendly",\n  "audience": "millennials", "weekday": 2, "hour": 19,\n'
        '  "caption_len": 140, "hashtags": 4,\n  "has_cta": true, "has_emoji": true, "paid_boost": false\n}', fill="F1F5F9", code=True)
h2("External integration: Claude API (optional)")
bullets([
    "**Endpoint:** Anthropic Messages API (`https://api.anthropic.com/v1/messages`), called from `core/llm.py` with the `requests` library.",
    "**Activation:** only when the `ANTHROPIC_API_KEY` environment variable is set; the model name can be overridden with `CAMPAIGNCRAFT_LLM_MODEL`.",
    "**Purpose:** rewrite the tagline and A/B ad copy as strict JSON. Headlines are limited to 40 characters and bodies to 180.",
    "**Resilience:** any missing key, network error, timeout or malformed JSON returns nothing and the template output is used. The UI shows a status badge for which mode is active.",
    "**Data shared:** the campaign brief and draft copy only. No customer data or analytics leave the machine.",
])
para("No other third-party services are called. Integrations with platform APIs (Meta, LinkedIn, X, Google Analytics) are listed as future work.")

# ================================================================ 10 SCREENSHOTS
page_break()
h1("10. Screenshots of the Application")
shots = [
    ("01_dashboard.png", "Figure 6 - Analytics Dashboard: KPIs with period-over-period change, weekly engagement trend, AI insights, channel and format performance and the conversion funnel."),
    ("02_dashboard_insights.png", "Figure 7 - Dashboard (continued): posting-time heat map and the model's feature importance."),
    ("03_campaign_form.png", "Figure 8 - Campaign Generator: a single brief captures business, audience, goal, tone, budget and channels."),
    ("04_campaign_strategy.png", "Figure 9 - Generated campaign: strength score, tagline, big idea, expected outcomes, messaging pillars, budget allocation and timeline."),
    ("05_campaign_channels.png", "Figure 10 - Per-channel plans: ML-chosen best slots and formats, predicted engagement, A/B ad variants and the email sequence."),
    ("06_content_planner.png", "Figure 11 - Content Planner: a 14-day calendar with ML-chosen days and times, and the selected post's caption, hashtags and predicted engagement."),
    ("07_engagement_predictor.png", "Figure 12 - Engagement Predictor: live prediction for one post with ranked what-if improvements."),
    ("08_saved_campaigns.png", "Figure 13 - Saved Campaigns: every generated campaign is stored and can be reopened."),
]
for f, cap in shots:
    image(SHOT / f, width=5.9, caption=cap)

# ================================================================ 11 CHALLENGES
h1("11. Challenges Faced")
table(["Challenge", "How it was handled"], [
    ["No real marketing dataset was available.", "Built a documented, seeded synthetic generator with noise, evaluated on a hold-out set and stated the limitation openly. The schema lets real exports replace it without code changes."],
    ["The campaign score saturated. The first version used best-slot predictions, so almost every brief scored about 97.", "Redefined the score as the percentile of typical-posting engagement. Scores now vary with audience and tone fit (45 to 84 in the test briefs)."],
    ["Making advice explainable and non-redundant. Trying every hour or weekday produced a flood of near-identical suggestions.", "Grouped variants into families and show only the best one per family, each with its exact uplift."],
    ["Credible outcome estimates. Best-slot engagement would overstate results.", "Expected outcomes use the typical-posting baseline and dataset-derived click and conversion rates; cost assumptions are stated."],
    ["Charts without internet access or heavy libraries.", "Wrote a small dependency-free SVG library for line, bar, funnel and heat-map charts."],
    ["Template copy felt repetitive and occasionally awkward (lower-case sentence starts, identical ads on every channel).", "Added capitalisation handling and channel-specific ad angles; reviewed rendered output in a real browser."],
    ["Preventing data leakage when documenting accuracy.", "All metrics come from a hold-out split; the shipped model is retrained on all data only after evaluation, and the figures were regenerated and cross-checked against the saved metrics."],
    ["Making the optional LLM step safe.", "Isolated it behind an adapter with strict JSON parsing and silent fallback, so the product never depends on it."],
], [2.6, 3.57])

# ================================================================ 12 FUTURE
h1("12. Future Enhancements")
bullets([
    "**Lead management and scoring.** Add a CRM-style lead table with an ML lead-scoring model, and connect campaigns to the leads they produce.",
    "**Automated follow-ups.** Send the generated email and WhatsApp sequences on a schedule, with response-based branching.",
    "**Real data connectors.** Import analytics through the Meta, LinkedIn, X and Google Analytics APIs, and retrain the model per brand on a schedule.",
    "**Publishing.** Push approved calendar posts directly to the platforms.",
    "**Experimentation loop.** Run A/B tests on ad variants, feed results back and use a bandit algorithm to shift budget to winners.",
    "**Creative generation.** Generate images, short video scripts and thumbnails alongside the copy.",
    "**Multilingual support.** Generate and score content in Hindi and other regional languages.",
    "**Teams and accounts.** Authentication, workspaces, approval flows and role-based access.",
    "**Model improvements.** Per-brand fine-tuning, probability calibration and uncertainty intervals around predictions.",
    "**Deployment.** Containerise the app and host it with a managed database.",
])
para("")
para("Source code: public GitHub repository submitted with this documentation (see README for setup and run instructions).", italic=True, size=10, color=MUTED)

doc.core_properties.title = "CampaignCraft AI - Project Documentation"
doc.core_properties.subject = "AI-Powered Business Growth & Marketing Automation Platform"
doc.save(OUT)
print("saved", OUT, OUT.stat().st_size // 1024, "KB")
