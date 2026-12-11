import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(108)

companies = [
    ("Apex Precision Tools Pvt Ltd", "Auto Ancillary"),
    ("Vanguard BioLabs Ltd", "Pharmaceuticals"),
    ("Kalinga Agro Foods Pvt Ltd", "Food Processing"),
    ("Deccan Solar Grid Pvt Ltd", "Renewable Energy"),
    ("Narmada Steel & Alloys Ltd", "Metals & Mining"),
    ("Malwa Textiles & Apparel Pvt Ltd", "Textiles"),
    ("Zenith Cloudware Solutions Pvt Ltd", "Enterprise SaaS"),
    ("Sahyadri ColdChain Logistics Pvt Ltd", "Logistics"),
    ("Bhopal InfraBuild Contractors Pvt Ltd", "Construction"),
    ("Eastern Marine Exports Pvt Ltd", "Seafood & Exports"),
    ("Indore Packaging & Polymers Pvt Ltd", "Packaging"),
    ("Coromandel Diagnostics Pvt Ltd", "Healthcare"),
    ("Vindhya Cement & Bricks Ltd", "Building Materials"),
    ("Chambal Dairy & Nutrition Pvt Ltd", "FMCG"),
    ("Orissa Ferro Tech Pvt Ltd", "Industrial Manufacturing"),
    ("Satpura Herbal Extracts Pvt Ltd", "Ayurveda & Chemicals"),
    ("Konkan Shipyard Components Pvt Ltd", "Marine Engineering"),
    ("Aravalli Granite & Stone Pvt Ltd", "Mining & Exports"),
    ("Gomti Auto Electricals Pvt Ltd", "EV Components"),
    ("Godavari Paper Mills Ltd", "Paper & Pulp"),
    ("Triveni MicroIrrigation Pvt Ltd", "AgriTech"),
    ("Ujjain Hospitality & Resorts Pvt Ltd", "Hospitality"),
    ("Patliputra Flour & Grain Mills Pvt Ltd", "Agri Processing"),
    ("Kaveri Precision Castings Pvt Ltd", "Foundry"),
    ("Brahmaputra Tea & Estates Ltd", "Plantations"),
]

rows = []
for idx, (name, sector) in enumerate(companies, start=201):
    rev = round(float(rng.uniform(600, 3200)), 1)
    margin = float(rng.uniform(0.07, 0.24))
    ebitda = round(rev * margin, 1)
    dep = round(ebitda * float(rng.uniform(0.12, 0.25)), 1)
    tnw = round(float(rng.uniform(220, 1100)), 1)
    existing_debt = round(tnw * float(rng.uniform(0.25, 2.2)), 1)
    interest = round(existing_debt * 0.095, 1)
    pat = round(max((ebitda - dep - interest) * 0.75, 8.0), 1)

    curr_liab = round(rev * float(rng.uniform(0.16, 0.38)), 1)
    curr_ratio_target = float(rng.uniform(0.95, 2.35))
    curr_assets = round(curr_liab * curr_ratio_target, 1)

    cc_ask = round(rev * float(rng.uniform(0.10, 0.22)), 0)
    tl_ask = round(tnw * float(rng.uniform(0.30, 0.75)), 0)
    cmr = int(rng.choice([2, 3, 4, 5, 6, 7, 8], p=[0.20, 0.22, 0.20, 0.14, 0.10, 0.08, 0.06]))
    auditor_qual = bool(cmr >= 7 and rng.random() < 0.65)
    litigation = int(1 if (cmr >= 7 and rng.random() < 0.5) else 0)

    rows.append({
        "applicant_id": f"APP-2026-{idx}",
        "company_name": name,
        "cin": f"U{rng.integers(10000,99999)}MP2020PTC{rng.integers(100000,999999)}",
        "sector": sector,
        "revenue": rev,
        "ebitda": ebitda,
        "depreciation": dep,
        "existing_interest": interest,
        "pat": pat,
        "current_assets": curr_assets,
        "current_liabilities": curr_liab,
        "total_outside_liabilities": round(curr_liab + existing_debt, 1),
        "tangible_net_worth": tnw,
        "existing_debt_lakhs": existing_debt,
        "cash_credit_lakhs": cc_ask,
        "term_loan_capex_lakhs": tl_ask,
        "cibil_cmr": cmr,
        "auditor_qualification": auditor_qual,
        "litigation_count": litigation,
    })

Path("data").mkdir(exist_ok=True)
df = pd.DataFrame(rows)
df.to_csv("data/msme_portfolio_dataset.csv", index=False)
print(f"Generated {len(df)} corporate borrowers at data/msme_portfolio_dataset.csv")