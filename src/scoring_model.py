import json
from pathlib import Path
from typing import Dict, Any
import numpy as np
import pandas as pd
import xgboost as xgb
import shap


FEATURE_COLS = [
    "current_ratio",
    "quick_ratio",
    "post_loan_tol_tnw",
    "interest_coverage_ratio",
    "ebitda_margin_pct",
    "base_dscr",
    "stressed_dscr",
    "cibil_cmr",
    "auditor_qualification",
    "litigation_count",
]


def _build_benchmark_dataset(n_samples: int = 1500, seed: int = 42) -> pd.DataFrame:
    """Generates calibrated Indian MSME underwriting records for training the PD model."""
    rng = np.random.default_rng(seed)

    current_ratio = rng.uniform(0.75, 2.80, n_samples)
    quick_ratio = np.clip(current_ratio - rng.uniform(0.15, 0.75, n_samples), 0.30, 2.40)
    post_loan_tol_tnw = rng.uniform(0.50, 4.80, n_samples)
    icr = rng.uniform(0.80, 12.0, n_samples)
    ebitda_margin = rng.uniform(4.0, 28.0, n_samples)
    base_dscr = rng.uniform(0.85, 3.20, n_samples)
    stressed_dscr = np.clip(base_dscr - rng.uniform(0.20, 0.85, n_samples), 0.40, 2.60)
    cibil_cmr = rng.integers(1, 11, n_samples)
    auditor_qual = rng.binomial(1, 0.22, n_samples)
    litigation_cnt = rng.choice([0, 1, 2, 3], size=n_samples, p=[0.70, 0.18, 0.08, 0.04])

    logit = (
        -1.8 * (current_ratio - 1.33)
        + 0.85 * (post_loan_tol_tnw - 2.0)
        - 0.25 * (icr - 2.5)
        - 2.2 * (stressed_dscr - 1.25)
        + 0.45 * (cibil_cmr - 4)
        + 1.65 * auditor_qual
        + 0.90 * litigation_cnt
        + rng.normal(0, 0.5, n_samples)
    )
    default = ((1 / (1 + np.exp(-logit))) > 0.50).astype(int)

    return pd.DataFrame({
        "current_ratio": current_ratio,
        "quick_ratio": quick_ratio,
        "post_loan_tol_tnw": post_loan_tol_tnw,
        "interest_coverage_ratio": icr,
        "ebitda_margin_pct": ebitda_margin,
        "base_dscr": base_dscr,
        "stressed_dscr": stressed_dscr,
        "cibil_cmr": cibil_cmr,
        "auditor_qualification": auditor_qual,
        "litigation_count": litigation_cnt,
        "default": default,
    })


class CreditScoringEngine:
    def __init__(self):
        df = _build_benchmark_dataset()
        self.model = xgb.XGBClassifier(
            n_estimators=120,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            eval_metric="logloss",
        )
        self.model.fit(df[FEATURE_COLS], df["default"])
        self.explainer = shap.TreeExplainer(self.model)

    @staticmethod
    def _grade_from_pd(pd_pct: float) -> Dict[str, str]:
        if pd_pct < 5.0:
            return {"internal_rating": "CR-1 (Prime)", "decision": "GO — Green Flag Fast-Track"}
        elif pd_pct < 12.0:
            return {"internal_rating": "CR-2 (Strong)", "decision": "GO — Green Flag Standard"}
        elif pd_pct < 25.0:
            return {"internal_rating": "CR-4 (Moderate)", "decision": "AMBER — Route to Risk & Legal for Covenants"}
        elif pd_pct < 45.0:
            return {"internal_rating": "CR-6 (Watchlist)", "decision": "AMBER-HIGH — Senior Committee + Collateral"}
        else:
            return {"internal_rating": "CR-8 (High Risk)", "decision": "NO-GO — Decline / Restructuring Only"}

    def evaluate(self, spread_data: Dict[str, Any]) -> Dict[str, Any]:
        r = spread_data["ratios"]
        d = spread_data["dues_vs_ability"]
        b = spread_data["bureau_and_audit"]

        row = pd.DataFrame([{
            "current_ratio": r["current_ratio"],
            "quick_ratio": r["quick_ratio"],
            "post_loan_tol_tnw": r["post_loan_tol_tnw"],
            "interest_coverage_ratio": r["interest_coverage_ratio"],
            "ebitda_margin_pct": r["ebitda_margin_pct"],
            "base_dscr": d["base_dscr"],
            "stressed_dscr": d["stressed_dscr"],
            "cibil_cmr": int(b["cibil_cmr"]),
            "auditor_qualification": int(bool(b["auditor_qualification"])),
            "litigation_count": int(b["litigation_count"]),
        }])

        pd_pct = round(float(self.model.predict_proba(row)[0][1]) * 100, 2)
        grade = self._grade_from_pd(pd_pct)
        shap_vals = self.explainer.shap_values(row)[0]

        drivers = sorted([
            {
                "feature": feat,
                "value": round(float(val), 2),
                "shap_impact": round(float(s_val), 3),
                "direction": "Increases Risk" if s_val > 0 else "Reduces Risk",
            }
            for feat, val, s_val in zip(FEATURE_COLS, row.iloc[0].values, shap_vals)
        ], key=lambda x: abs(x["shap_impact"]), reverse=True)

        return {
            "probability_of_default_pct": pd_pct,
            "internal_rating": grade["internal_rating"],
            "decision": grade["decision"],
            "top_shap_drivers": drivers[:5],
        }


if __name__ == "__main__":
    from spreader import spread_financials

    engine = CreditScoringEngine()
    for sample_file in [
        "data/sample_applications/applicant_alpha_prime.json",
        "data/sample_applications/applicant_beta_stressed.json",
    ]:
        raw = json.loads(Path(sample_file).read_text())
        spread = spread_financials(raw)
        score = engine.evaluate(spread)
        print(f"\n=== {spread['company_name']} ===")
        print("Rating:", score["internal_rating"], "| PD:", f"{score['probability_of_default_pct']}%")
        print("Decision:", score["decision"])
        print("Top SHAP Drivers:", score["top_shap_drivers"])