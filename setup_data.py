import json
from pathlib import Path

Path("data/sample_applications").mkdir(parents=True, exist_ok=True)
Path("data/rbi_circulars").mkdir(parents=True, exist_ok=True)
Path("outputs").mkdir(parents=True, exist_ok=True)

alpha = {
    "applicant_id": "APP-2026-101",
    "company_name": "Alpha TechSystems Pvt Ltd",
    "cin": "U72900KA2021PTC148920",
    "segment": "MSME - Mid-Corporate",
    "sector": "Enterprise SaaS & Industrial Automation",
    "facility_requested": {
        "cash_credit_lakhs": 150.0,
        "term_loan_capex_lakhs": 350.0,
        "total_facility_lakhs": 500.0,
        "offered_interest_rate": 0.085,
        "tenure_years": 5,
        "wc_purpose": "Working capital cycle & client onboarding",
        "capex_purpose": "R&D infrastructure and multi-site expansion",
    },
    "capital_structure": {
        "equity_lakhs": 600.0,
        "cost_of_equity": 0.15,
        "existing_debt_lakhs": 100.0,
        "existing_cost_of_debt": 0.09,
        "tax_rate": 0.25,
    },
    "financials_lakhs": {
        "revenue": 1240.0,
        "ebitda": 248.0,
        "depreciation": 32.0,
        "existing_interest": 9.0,
        "pat": 155.0,
        "current_assets": 460.0,
        "inventory": 95.0,
        "receivables": 240.0,
        "cash": 125.0,
        "current_liabilities": 210.0,
        "total_outside_liabilities": 310.0,
        "tangible_net_worth": 600.0,
    },
    "bureau_and_audit": {
        "cibil_cmr": 2,
        "dpd_history": "0 DPD in last 24 months",
        "auditor_qualification": False,
        "auditor_notes": "Unqualified audit opinion. Statutory dues current; debtors < 60 days.",
        "litigation_count": 0,
        "litigation_details": [],
        "sector_news": [
            "Strong enterprise capex cycle driving B2B automation orders across Tier-1 manufacturers"
        ],
    },
}

beta = {
    "applicant_id": "APP-2026-102",
    "company_name": "Beta Precision Components Pvt Ltd",
    "cin": "U28999MH2018PTC310455",
    "segment": "MSME - Manufacturing",
    "sector": "Auto Ancillary & Tooling",
    "facility_requested": {
        "cash_credit_lakhs": 300.0,
        "term_loan_capex_lakhs": 450.0,
        "total_facility_lakhs": 750.0,
        "offered_interest_rate": 0.105,
        "tenure_years": 5,
        "wc_purpose": "Working capital gap funding",
        "capex_purpose": "CNC machinery expansion",
    },
    "capital_structure": {
        "equity_lakhs": 320.0,
        "cost_of_equity": 0.16,
        "existing_debt_lakhs": 580.0,
        "existing_cost_of_debt": 0.105,
        "tax_rate": 0.25,
    },
    "financials_lakhs": {
        "revenue": 1650.0,
        "ebitda": 165.0,
        "depreciation": 55.0,
        "existing_interest": 61.0,
        "pat": 36.0,
        "current_assets": 680.0,
        "inventory": 310.0,
        "receivables": 340.0,
        "cash": 30.0,
        "current_liabilities": 620.0,
        "total_outside_liabilities": 1200.0,
        "tangible_net_worth": 320.0,
    },
    "bureau_and_audit": {
        "cibil_cmr": 7,
        "dpd_history": "1 instance of 45 DPD in Q2 FY26",
        "auditor_qualification": True,
        "auditor_notes": "Emphasis of matter: Receivables >180 days at Rs 145L; delayed EPF deposit noted.",
        "litigation_count": 1,
        "litigation_details": ["Pending MSME Samadhaan vendor dispute of Rs 42 lakhs"],
        "sector_news": [
            "Auto component suppliers facing working capital stretch amid OEM schedule revisions"
        ],
    },
}

Path("data/sample_applications/applicant_alpha_prime.json").write_text(json.dumps(alpha, indent=2))
Path("data/sample_applications/applicant_beta_stressed.json").write_text(json.dumps(beta, indent=2))
print("Sample borrower JSON files created successfully!")