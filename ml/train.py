"""Train the engagement-rate predictor and save model + metrics.

Usage:  python -m ml.train
Compares Ridge, Random Forest and Gradient Boosting using 5-fold CV R^2 on a
log-transformed target, keeps the best, evaluates on a held-out 20% test split
and stores permutation feature importances for the dashboard.
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from core.constants import CATEGORICAL, FEATURES, NUMERIC

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "social_posts.csv"
MODEL = ROOT / "models" / "engagement_model.joblib"
METRICS = ROOT / "models" / "metrics.json"


def make_pipeline(regressor):
    pre = ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("num", StandardScaler(), NUMERIC),
        ]
    )
    reg = TransformedTargetRegressor(regressor=regressor, func=np.log, inverse_func=np.exp)
    return Pipeline([("pre", pre), ("reg", reg)])


def main():
    df = pd.read_csv(DATA)
    X, y = df[FEATURES], df["engagement_rate"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=7)

    candidates = {
        "Ridge Regression": Ridge(alpha=1.0),
        "Random Forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=3, n_jobs=-1, random_state=7),
        "Gradient Boosting": GradientBoostingRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.9, random_state=7),
    }
    comparison = []
    best_name, best_cv = None, -1e9
    for name, reg in candidates.items():
        pipe = make_pipeline(reg)
        cv = cross_val_score(pipe, X_tr, y_tr, cv=5, scoring="r2")
        pipe.fit(X_tr, y_tr)
        pred = pipe.predict(X_te)
        comparison.append(
            {
                "model": name,
                "cv_r2": round(float(cv.mean()), 4),
                "test_r2": round(float(r2_score(y_te, pred)), 4),
                "test_mae": round(float(mean_absolute_error(y_te, pred)), 4),
            }
        )
        print(comparison[-1])
        if cv.mean() > best_cv:
            best_name, best_cv = name, cv.mean()

    best = make_pipeline(candidates[best_name]).fit(X_tr, y_tr)
    pred = best.predict(X_te)
    imp = permutation_importance(best, X_te, y_te, n_repeats=8, random_state=7, scoring="r2")
    importances = sorted(
        ({"feature": f, "importance": round(float(m), 4)} for f, m in zip(FEATURES, imp.importances_mean)),
        key=lambda d: -d["importance"],
    )
    # Retrain on all data for the shipped model.
    final = make_pipeline(candidates[best_name]).fit(X, y)
    MODEL.parent.mkdir(exist_ok=True)
    joblib.dump(final, MODEL)

    metrics = {
        "best_model": best_name,
        "n_rows": int(len(df)),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "test_r2": round(float(r2_score(y_te, pred)), 4),
        "test_mae": round(float(mean_absolute_error(y_te, pred)), 4),
        "test_mape": round(float(np.mean(np.abs(pred - y_te) / y_te)) * 100, 2),
        "comparison": comparison,
        "feature_importance": importances,
    }
    METRICS.write_text(json.dumps(metrics, indent=2))
    print(f"Best: {best_name}  R2={metrics['test_r2']}  MAE={metrics['test_mae']}  -> {MODEL}")


if __name__ == "__main__":
    main()
