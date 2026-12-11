import json
from pathlib import Path
from typing import Dict, Any


def spread_financials(app_data: Dict[str, Any], revenue_shock_pct: float = 0.15) -> Dict[str, Any]:
    fin = app_data["financials_lakhs"]
    loan = app_data["facility_requested"]
    cap = app_data["capital_structure"]
    audit = app_data["bureau_and_audit"]

    # 1. Core Commercial Banking Ratios
    current_ratio = round(fin["current_assets"] / max(fin["current_liabilities"], 1.0), 2)
    quick_ratio = round((fin["current_assets"] - fin["inventory"]) / max(fin["current_liabilities"], 1.0), 2)
    pre_tol_tnw = round(fin["total_outside_liabilities"] / max(fin["tangible_net_worth"], 1.0), 2)
    post_tol_tnw = round(
        (fin["total_outside_liabilities"] + loan["total_facility_lakhs"]) / max(fin["tangible_net_worth"], 1.0), 2
    )
    ebit = fin["ebitda"] - fin["depreciation"]
    icr = round(ebit / max(fin["existing_interest"], 1.0), 2)
    ebitda_margin = round((fin["ebitda"] / max(fin["revenue"], 1.0)) * 100, 2)

    # 2. Capital Structure & WACC Optimization (Pre-Loan vs Post-Loan)
    eq = cap["equity_lakhs"]
    ke = cap["cost_of_equity"]
    kd = cap["existing_cost_of_debt"]
    tax = cap["tax_rate"]

    pre_debt = cap["existing_debt_lakhs"]
    wacc_pre = round(((eq / (eq + pre_debt)) * ke + (pre_debt / (eq + pre_debt)) * kd * (1 - tax)) * 100, 2)

    post_debt = pre_debt + loan["total_facility_lakhs"]
    new_kd = loan["offered_interest_rate"]
    wacc_post = round(((eq / (eq + post_debt)) * ke + (post_debt / (eq + post_debt)) * new_kd * (1 - tax)) * 100, 2)

    # 3. Dues vs. Repayment Ability (Base Case vs Stressed Revenue Shock)
    tenure = max(loan.get("tenure_years", 5), 1)
    annual_tl_principal = loan["term_loan_capex_lakhs"] / tenure
    annual_new_interest = (loan["term_loan_capex_lakhs"] + 0.70 * loan["cash_credit_lakhs"]) * new_kd
    total_annual_dues = round(fin["existing_interest"] + annual_tl_principal + annual_new_interest, 2)

    base_cash_avail = round(fin["pat"] + fin["depreciation"] + fin["existing_interest"], 2)
    base_dscr = round(base_cash_avail / max(total_annual_dues, 1.0), 2)

    stressed_ebitda = fin["ebitda"] - (revenue_shock_pct * fin["revenue"] * 0.65)
    stressed_cash_avail = round(max(stressed_ebitda * (1 - tax), 0.0), 2)
    stressed_dscr = round(stressed_cash_avail / max(total_annual_dues, 1.0), 2)

    financial_difficulty = bool(stressed_dscr < 1.15 or current_ratio < 1.10)

    return {
        "applicant_id": app_data["applicant_id"],
        "company_name": app_data["company_name"],
        "cin": app_data["cin"],
        "sector": app_data["sector"],
        "ratios": {
            "current_ratio": current_ratio,
            "quick_ratio": quick_ratio,
            "pre_loan_tol_tnw": pre_tol_tnw,
            "post_loan_tol_tnw": post_tol_tnw,
            "interest_coverage_ratio": icr,
            "ebitda_margin_pct": ebitda_margin,
        },
        "wacc_analysis": {
            "wacc_pre_loan_pct": wacc_pre,
            "wacc_post_loan_pct": wacc_post,
            "wacc_delta_bps": round((wacc_pre - wacc_post) * 100, 0),
        },
        "dues_vs_ability": {
            "annual_debt_obligations_lakhs": total_annual_dues,
            "base_cash_available_lakhs": base_cash_avail,
            "base_dscr": base_dscr,
            "stressed_cash_available_lakhs": stressed_cash_avail,
            "stressed_dscr": stressed_dscr,
            "financial_difficulty_flag": financial_difficulty,
        },
        "bureau_and_audit": audit,
        "facility_requested": loan,
    }


if __name__ == "__main__":
    for sample_file in [
        "data/sample_applications/applicant_alpha_prime.json",
        "data/sample_applications/applicant_beta_stressed.json",
    ]:
        raw = json.loads(Path(sample_file).read_text())
        result = spread_financials(raw)
        print(f"\n=== {result['company_name']} ===")
        print("Ratios:", result["ratios"])
        print("WACC:", result["wacc_analysis"])
        print("Dues vs Ability:", result["dues_vs_ability"])