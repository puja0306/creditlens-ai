import html
import json
import re
import sys
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.append(str(Path(__file__).parent / "src"))
from spreader import spread_financials
from scoring_model import CreditScoringEngine
from rag_compliance import RBIComplianceEngine
from cam_generator import generate_covenants, draft_executive_note, export_cam_pdf

st.set_page_config(
    page_title="CreditLens AI — Commercial Credit Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Comprehensive Website, Underwriting & Banking Intelligence for Crens in Duty ---
WEBSITE_AND_BANKING_KB = {
    "dscr": (
        "**Debt Service Coverage Ratio (DSCR)** measures cash flow available to service annual debt obligations:\n"
        "- **Formula:** `(PAT + Depreciation + Interest) / (Annual Principal + Annual Interest)`\n"
        "- **Website Policy Floor:** `>= 1.25x` in Base Case and `>= 1.15x` under the Revenue Stress Shock slider. Below `1.15x` triggers a financial difficulty flag."
    ),
    "tol/tnw": (
        "**Total Outside Liabilities to Tangible Net Worth (TOL/TNW)** measures total debt leverage against promoter net worth:\n"
        "- **Pre-Loan Norm:** `<= 2.00x` | **Post-Sanction Norm:** `<= 2.50x`. Exceeding `2.50x` indicates over-leveraging after adding the new facility."
    ),
    "wacc": (
        "**Weighted Average Cost of Capital (WACC)** blends after-tax cost of debt and cost of equity:\n"
        "- Replacing expensive `15%` equity weight with lower-cost tax-shielded bank debt (`25%` tax rate) lowers post-sanction WACC (shown in basis points `-bps` on the 4th KPI tile)."
    ),
    "cmr": (
        "**CIBIL Commercial Rank (CMR-1 to CMR-10)** scores MSME and corporate creditworthiness:\n"
        "- **CMR-1 to CMR-3:** Prime / Low Risk | **CMR-4 to CMR-6:** Moderate Risk | **CMR-7 to CMR-10:** High Risk / Sub-prime (triggers Credit Committee escalation or decline)."
    ),
    "shap": (
        "**SHAP (SHapley Additive exPlanations)** explains the XGBoost Probability of Default (PD) shown in Tab 2:\n"
        "- **Orange Bars (`-` negative SHAP):** Push default probability *down* (credit strengths).\n"
        "- **Red Bars (`+` positive SHAP):** Push default probability *up* (risk drivers)."
    ),
    "pd": (
        "**12-Month Probability of Default (PD)** is predicted by the calibrated XGBoost credit scoring engine (2nd KPI tile) and mapped to an internal risk grade (`CR-1` through `CR-6`) and decision (`GO`, `AMBER`, or `NO-GO`)."
    ),
    "mpbf": (
        "**Maximum Permissible Bank Finance (MPBF / Turnover Method)** under RBI working capital rules:\n"
        "- Typically `20%` of projected annual turnover for MSMEs, backed by paid inventory and receivables aged under 90 days."
    ),
    "ews": (
        "**Early Warning System (EWS)** (bottom of Tab 4 — *CAM Export & EWS*) simulates post-disbursement account monitoring:\n"
        "- If monthly escrow/GST cash inflows drop by `20% or more` (`<= -20%`), an automated drawing power freeze is triggered."
    ),
    "cam": (
        "**Credit Appraisal Memorandum (CAM)** (Tab 4 — *CAM Export & EWS*) is the formal sanction document generated for the Credit Committee. You can edit the Executive Appraisal Summary on screen and click **Download CAM PDF**."
    ),
    "current ratio": (
        "**Current Ratio** (`Current Assets / Current Liabilities`) measures short-term liquidity. Policy benchmark on Tab 1 is `>= 1.25x`."
    ),
    "quick ratio": (
        "**Quick Ratio** (`(Current Assets - Inventory) / Current Liabilities`) tests immediate liquidity without relying on stock sales. Policy benchmark on Tab 1 is `>= 0.90x`."
    ),
    "icr": (
        "**Interest Coverage Ratio (ICR)** (`EBITDA / Total Interest`) measures operating earnings cushion to pay interest. Policy benchmark on Tab 1 is `>= 2.00x`."
    ),
    "ebitda": (
        "**EBITDA** (Earnings Before Interest, Taxes, Depreciation & Amortization) measures core operating cash profit. Policy benchmark for EBITDA Margin on Tab 1 is `>= 12.0%`."
    ),
    "cash credit": (
        "**Cash Credit (CC)** is a revolving working capital facility funded against inventory and book debts (`<90 days`), audited under RBI Turnover/MPBF norms."
    ),
    "term loan": (
        "**Capex Term Loan (TL)** is a fixed-tenure installment loan for machinery or infrastructure expansion, ring-fenced via vendor disbursement and a CA end-use certificate."
    ),
    "cin": (
        "**Corporate Identification Number (CIN)** is the unique 21-character registration ID issued by the Ministry of Corporate Affairs (MCA) shown in the borrower header banner."
    ),
}


def answer_crens_query(
    prompt: str,
    app_data: dict,
    spread: dict,
    score: dict,
    checks: list,
    covenants: list,
    shock_pct: float,
) -> str:
    q = prompt.lower().strip()
    comp = spread["company_name"]
    app_id = spread["applicant_id"]
    fin = app_data["financials_lakhs"]
    loan = spread["facility_requested"]
    cap = app_data["capital_structure"]
    r = spread["ratios"]
    d = spread["dues_vs_ability"]
    w = spread["wacc_analysis"]
    b = spread["bureau_and_audit"]

    # 1. Website Tour / UI Structure / Pages / Tabs / Buttons / How it works
    if any(k in q for k in ["website", "site", "page", "tab", "navigate", "navigation", "feature", "how to use", "how does this work", "interface", "ui", "screen", "button", "slider", "dashboard", "step"]):
        return (
            "### CreditLens AI — Complete Website Guide\n"
            "This platform is organized into **3 progressive stages**:\n"
            "- **Stage 01 — Welcome Studio:** Full-screen landing screen introducing CreditLens AI with the **Enter Studio →** launch button.\n"
            "- **Stage 02 — Borrower Dossier Studio:** Choose a pre-loaded corporate dossier, upload a custom `.json` borrower packet, or enter financials manually.\n"
            "- **Stage 03 — Underwriting Workspace (Current Screen):**\n"
            "  - **Top Controls:** **← Change Borrower** button and **Revenue Stress Shock (%)** slider (`5%–30%`) that dynamically recalculates Stressed DSCR.\n"
            "  - **4 KPI Tiles:** Internal Credit Grade, 12M Default Probability (PD), Stressed DSCR, and Post-Sanction WACC.\n"
            "  - **Tab 1 (*Financials & Cash Flow*):** Bar chart comparing Base Cash Flow, Stressed Cash Flow, and Annual Debt Dues alongside 5 policy ratio benchmarks.\n"
            "  - **Tab 2 (*SHAP Risk Attribution*):** Horizontal SHAP bar chart and feature table showing what drives the XGBoost PD score.\n"
            "  - **Tab 3 (*RBI & Bureau Audit*):** Regulatory checks mapped to RBI Master Directions.\n"
            "  - **Tab 4 (*CAM Export & EWS*):** Editable executive memo, sanction covenants, **Download CAM PDF** button, committee routing buttons, and the **Early Warning System (EWS)** inflow simulator.\n"
            "  - **Right Panel (*Crens in Duty*):** Your live AI underwriting co-pilot."
        )

    # 2. Chart & Visual Interpretation ("explain chart", "explain graph", "read shap", "benchmarks")
    if any(k in q for k in ["chart", "graph", "bar", "visual", "benchmark", "table", "kpi", "tile"]):
        return (
            f"### Reading the Charts & KPIs for {comp}\n"
            f"- **Top 4 KPI Tiles:** Grade **{score['internal_rating']}** (`CMR-{b['cibil_cmr']}`), 12M PD **{score['probability_of_default_pct']}%**, Stressed DSCR **{d['stressed_dscr']}x** (at `-{int(shock_pct*100)}%` shock), and Post-Loan WACC **{w['wacc_post_loan_pct']}%** (`-{int(w['wacc_delta_bps'])} bps`).\n"
            f"- **Cash Flow vs. Debt Service Chart (Tab 1):** Compares Base Cash (`₹{d['base_cash_available_lakhs']:,.1f}L`) and Stressed Cash (`₹{d['stressed_cash_available_lakhs']:,.1f}L`) against Annual Debt Dues (`₹{d['annual_debt_obligations_lakhs']:,.1f}L`). Both cash bars should stay taller than the brown Debt Dues bar.\n"
            f"- **SHAP Chart (Tab 2):** Orange bars pointing left (`-`) lower default risk; red bars pointing right (`+`) increase default risk."
        )

    # 3. Explicit Glossary / Term Definitions
    is_definition_ask = any(
        phrase in q for phrase in ["what is", "what does", "define", "meaning of", "explain term", "how is", "formula", "full form"]
    )
    if is_definition_ask:
        for term, explanation in WEBSITE_AND_BANKING_KB.items():
            if (
                term in q
                or (term == "tol/tnw" and ("leverage" in q or "tol" in q or "tnw" in q))
                or (term == "icr" and "interest coverage" in q)
                or (term == "pd" and "probability of default" in q)
            ):
                return f"### Concept Guide: {term.upper()}\n{explanation}"

    # 4. P&L / Loss / Profitability / Margins / Revenue
    if any(k in q for k in ["loss", "profit", "pat", "ebitda", "margin", "revenue", "sales", "p&l", "pnl", "income", "earning", "depreciation", "interest"]):
        ebitda_m = r["ebitda_margin_pct"]
        pat_m = round((fin["pat"] / max(fin["revenue"], 1.0)) * 100, 2)
        loss_note = (
            f"**Net Loss Alert:** {comp} reported a net loss of **₹{abs(fin['pat']):,.1f}L** (`{pat_m}%` PAT margin), "
            "requiring strict cash-flow ring-fencing and promoter equity support."
            if fin["pat"] < 0
            else f"**Profitable Operations:** {comp} generated **₹{fin['pat']:,.1f}L** in Net Profit (`{pat_m}%` PAT margin)."
        )
        return (
            f"### P&L & Margin Breakdown — {comp}\n"
            f"- **Revenue from Operations:** `₹{fin['revenue']:,.1f} Lakhs`\n"
            f"- **Operating EBITDA:** `₹{fin['ebitda']:,.1f} Lakhs` (**{ebitda_m}%** margin vs `12.0%` policy norm)\n"
            f"- **Depreciation & Amortization:** `₹{fin['depreciation']:,.1f} Lakhs`\n"
            f"- **Existing Finance Cost:** `₹{fin['existing_interest']:,.1f} Lakhs` (ICR: `{r['interest_coverage_ratio']}x`)\n"
            f"- **Profit After Tax (PAT):** `₹{fin['pat']:,.1f} Lakhs` (`{pat_m}%`)\n\n"
            f"{loss_note}"
        )

    # 5. Balance Sheet / Working Capital / Liquidity
    if any(k in q for k in ["balance sheet", "asset", "liabilit", "inventory", "receivable", "cash", "net worth", "tnw", "equity", "working capital", "liquidity", "current ratio", "quick ratio", "leverage"]):
        return (
            f"### Balance Sheet & Liquidity — {comp}\n"
            f"- **Total Current Assets:** `₹{fin['current_assets']:,.1f}L` *(Cash: `₹{fin['cash']:,.1f}L` | Receivables: `₹{fin['receivables']:,.1f}L` | Inventory: `₹{fin['inventory']:,.1f}L`)*\n"
            f"- **Total Current Liabilities:** `₹{fin['current_liabilities']:,.1f}L`\n"
            f"- **Tangible Net Worth (TNW):** `₹{fin['tangible_net_worth']:,.1f}L` | **Total Outside Liabilities:** `₹{fin['total_outside_liabilities']:,.1f}L`\n"
            f"- **Current Ratio:** `{r['current_ratio']}x` (`>= 1.25x` norm) | **Quick Ratio:** `{r['quick_ratio']}x` (`>= 0.90x` norm)\n"
            f"- **Leverage (TOL/TNW):** Pre-loan `{r['pre_loan_tol_tnw']}x` → Post-loan `{r['post_loan_tol_tnw']}x` (`<= 2.50x` norm)"
        )

    # 6. Loan Facility / Pricing / Tenure / WACC
    if any(k in q for k in ["loan", "facility", "cc", "cash credit", "term loan", "capex", "rate", "interest rate", "tenure", "purpose", "wacc", "cost of capital", "ask", "collateral"]):
        return (
            f"### Credit Facility & Capital Structure — {comp}\n"
            f"- **Total Facility Requested:** **₹{loan['total_facility_lakhs']:,.1f} Lakhs** at **{loan['offered_interest_rate']*100:.2f}% p.a.** for **{loan['tenure_years']} years**\n"
            f"- **Working Capital (Cash Credit):** `₹{loan['cash_credit_lakhs']:,.1f}L` — *{loan.get('wc_purpose', 'Working capital cycle')}*\n"
            f"- **Capex Term Loan:** `₹{loan['term_loan_capex_lakhs']:,.1f}L` — *{loan.get('capex_purpose', 'Fixed asset expansion')}*\n"
            f"- **Existing Debt:** `₹{cap['existing_debt_lakhs']:,.1f}L` (at `{cap['existing_cost_of_debt']*100:.2f}%`) | **Promoter Equity:** `₹{cap['equity_lakhs']:,.1f}L`\n"
            f"- **WACC Impact:** Shifts from `{w['wacc_pre_loan_pct']}%` pre-loan to **{w['wacc_post_loan_pct']}%** post-sanction (`-{int(w['wacc_delta_bps'])} bps`)"
        )

    # 7. DSCR / Stress Test / Repayment Ability
    if any(k in q for k in ["dscr", "stress", "repay", "dues", "obligation", "shock", "coverage", "ability"]):
        status_txt = (
            "**Stress Breach:** Stressed DSCR drops below the `1.15x` policy floor, triggering heightened covenant protection."
            if d["financial_difficulty_flag"]
            else "**Resilient Coverage:** Borrower maintains debt-service cushion even under revenue contraction."
        )
        return (
            f"### Debt Service & Stress Analysis (-{int(shock_pct*100)}% Shock)\n"
            f"- **Normal Cash Available:** `₹{d['base_cash_available_lakhs']:,.1f}L` → **Base DSCR:** `{d['base_dscr']}x` (Norm `>= 1.25x`)\n"
            f"- **Stressed Cash Available:** `₹{d['stressed_cash_available_lakhs']:,.1f}L` → **Stressed DSCR:** `{d['stressed_dscr']}x` (Norm `>= 1.15x`)\n"
            f"- **Annual Debt Obligations (P+I):** `₹{d['annual_debt_obligations_lakhs']:,.1f}L`\n\n"
            f"{status_txt}"
        )

    # 8. Risk Rating / PD / SHAP / Decision
    if any(k in q for k in ["why", "score", "pd", "rating", "grade", "shap", "driver", "decision", "risk", "model", "xgboost", "approve", "decline"]):
        drivers_md = "\n".join(
            [f"- **{x['feature']}** (`{x['value']}`): {x['direction']} (`SHAP {x['shap_impact']:+.3f}`)" for x in score["top_shap_drivers"]]
        )
        return (
            f"### Credit Risk & SHAP Attribution — {comp}\n"
            f"- **Underwriting Decision:** **{score['decision']}**\n"
            f"- **Internal Grade:** **{score['internal_rating']}** | **12M Default Probability (PD):** **{score['probability_of_default_pct']}%**\n\n"
            f"**Feature-Level SHAP Breakdown:**\n{drivers_md}"
        )

    # 9. RBI Compliance / Bureau / CIBIL / Audit / Litigation
    if any(k in q for k in ["rbi", "compliance", "circular", "norm", "legal", "litigation", "audit", "auditor", "cibil", "bureau", "dpd", "news", "sector"]):
        rbi_md = "\n".join([f"- **{c['area']}** [`{c['status']}`]: {c['finding']} *({c['citation']})*" for c in checks])
        lit_str = "; ".join(b.get("litigation_details", [])) if b.get("litigation_details") else "No pending litigation or tax disputes."
        news_str = "; ".join(b.get("sector_news", ["No adverse sector alerts."]))
        return (
            f"### Regulatory, Bureau & Legal Diligence — {comp}\n"
            f"- **CIBIL Commercial Rank:** `CMR-{b['cibil_cmr']}` ({b.get('dpd_history', 'Verified')})\n"
            f"- **Statutory Auditor:** `{'QUALIFIED' if b.get('auditor_qualification') else 'UNQUALIFIED'}` — {b.get('auditor_notes', 'Clean report')}\n"
            f"- **Litigation (`{b.get('litigation_count', 0)}`):** {lit_str}\n"
            f"- **Sector Intelligence:** {news_str}\n\n"
            f"**RBI Master Directions Audit:**\n{rbi_md}"
        )

    # 10. Covenants / EWS / CAM PDF
    if any(k in q for k in ["covenant", "condition", "mitigat", "sanction", "ews", "cam", "pdf", "freeze", "committee"]):
        cov_md = "\n".join([f"- {c}" for c in covenants])
        return (
            f"### Sanction Covenants, CAM & EWS — {comp}\n"
            f"**Triggered Sanction Covenants:**\n{cov_md}\n\n"
            f"**CAM Export & EWS (Tab 4):** Download the formatted committee PDF in Tab 4 or test the monthly escrow inflow slider (`<= -20%` triggers an automatic drawing power freeze)."
        )

    # 11. Full Company & Website Summary
    if any(k in q for k in ["everything", "overview", "summary", "profile", "company", "about", "all", "full", "detail", "cin", "segment"]):
        return (
            f"### Complete Dossier Brief — {comp} (`{app_id}`)\n"
            f"- **Corporate Identity:** CIN `{spread['cin']}` | Segment: `{app_data.get('segment', 'MSME')}` | Sector: `{spread['sector']}`\n"
            f"- **Facility Ask:** `₹{loan['total_facility_lakhs']:,.1f}L` (`₹{loan['cash_credit_lakhs']}L` CC + `₹{loan['term_loan_capex_lakhs']}L` TL @ `{loan['offered_interest_rate']*100:.2f}%`)\n"
            f"- **Financial Snapshot:** Revenue `₹{fin['revenue']:,.1f}L` | EBITDA `₹{fin['ebitda']:,.1f}L` (`{r['ebitda_margin_pct']}%`) | PAT `₹{fin['pat']:,.1f}L` | TNW `₹{fin['tangible_net_worth']:,.1f}L`\n"
            f"- **Risk & Coverage:** Grade **{score['internal_rating']}** | PD **{score['probability_of_default_pct']}%** | Base DSCR `{d['base_dscr']}x` | Stressed DSCR `{d['stressed_dscr']}x` | `CMR-{b['cibil_cmr']}`\n"
            f"- **Recommendation:** **{score['decision']}**"
        )

    # 12. Direct Glossary Match
    for term, explanation in WEBSITE_AND_BANKING_KB.items():
        if re.search(rf"\b{re.escape(term)}\b", q):
            return f"### Concept Guide: {term.upper()}\n{explanation}"

    # Default Helpful Menu
    return (
        f"**Crens in Duty** is synced with **{comp}** (`{app_id}` | Grade **{score['internal_rating']}** | PD **{score['probability_of_default_pct']}%**).\n\n"
        "Ask me anything about the **website or active borrower**:\n"
        "- **Website & Tabs:** *\"How does this website work?\"* or *\"Explain the charts and KPIs\"*\n"
        "- **Full Company Brief:** *\"Give me a full overview of this company\"*\n"
        "- **P&L, Margins & Losses:** *\"Analyze revenue, EBITDA, and net profit or loss\"*\n"
        "- **Balance Sheet & Ratios:** *\"Break down working capital, inventory, and leverage\"*\n"
        "- **Risk, SHAP & RBI:** *\"Why did it get this PD score and RBI status?\"*\n"
        "- **Banking Terms:** *\"What is DSCR, TOL/TNW, MPBF, EWS, or WACC?\"*"
    )


# --- Custom Typography & Editorial Warm-Orange Styling ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700;9..144,800&family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Space Grotesk', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }
    h1, h2, .editorial-serif {
        font-family: 'Fraunces', Georgia, serif !important;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header[data-testid="stHeader"] {background: transparent; height: 0px;}
    section[data-testid="stSidebar"] {display: none !important;}
    button[kind="header"] {display: none !important;}

    @keyframes floatSlow {
        0%   { transform: translateY(0px) rotate(0deg); }
        50%  { transform: translateY(-22px) rotate(6deg); }
        100% { transform: translateY(0px) rotate(0deg); }
    }
    @keyframes floatReverse {
        0%   { transform: translateY(0px) rotate(0deg); }
        50%  { transform: translateY(18px) rotate(-6deg); }
        100% { transform: translateY(0px) rotate(0deg); }
    }
    @keyframes pulseDot {
        0%   { box-shadow: 0 0 0 0 rgba(22, 163, 74, 0.55); }
        70%  { box-shadow: 0 0 0 8px rgba(22, 163, 74, 0); }
        100% { box-shadow: 0 0 0 0 rgba(22, 163, 74, 0); }
    }

    .stepper-bar {
        background: #FFFFFF;
        border: 1.5px solid #FED7AA;
        border-radius: 999px;
        padding: 10px 24px;
        margin-bottom: 22px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 6px 20px rgba(234, 88, 12, 0.06);
    }
    .sb-brand {
        font-family: 'Fraunces', serif;
        font-size: 20px;
        font-weight: 800;
        color: #EA580C;
        letter-spacing: -0.02em;
    }
    .sb-steps {
        display: flex;
        gap: 12px;
        align-items: center;
        font-size: 13px;
        font-weight: 600;
    }
    .step-pill {
        padding: 5px 14px;
        border-radius: 999px;
        background: #FFF7ED;
        color: #9A3412;
    }
    .step-pill.active {
        background: #EA580C;
        color: #FFFFFF;
    }

    .studio-header {
        text-align: center;
        margin: 8px 0 26px 0;
    }
    .studio-kicker {
        display: inline-block;
        background: #FFEDD5;
        color: #C2410C;
        padding: 5px 14px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 10px;
    }
    .studio-title {
        font-family: 'Fraunces', serif;
        font-size: 38px;
        font-weight: 800;
        color: #1C1917;
        margin: 0 0 8px 0;
        letter-spacing: -0.02em;
    }
    .studio-sub {
        font-size: 16px;
        color: #57534E;
    }
    .company-preview-card {
        background: #FFFFFF;
        border: 2px solid #FED7AA;
        border-radius: 24px;
        padding: 24px 26px;
        box-shadow: 0 12px 30px rgba(234, 88, 12, 0.07);
        margin-top: 10px;
    }
    .cp-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #FFEDD5;
        padding-bottom: 14px;
        margin-bottom: 16px;
    }
    .cp-name {
        font-family: 'Fraunces', serif;
        font-size: 24px;
        font-weight: 800;
        color: #1C1917;
    }
    .cp-tag {
        background: #FFF7ED;
        color: #EA580C;
        border: 1px solid #FDBA74;
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
    }
    .cp-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 14px;
    }
    .cp-stat {
        background: #FFFBF5;
        border: 1px solid #FDE68A;
        border-radius: 16px;
        padding: 14px 16px;
    }
    .cp-stat-lbl {
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #78716C;
    }
    .cp-stat-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 20px;
        font-weight: 700;
        color: #EA580C;
        margin-top: 4px;
    }

    .ws-banner {
        background: linear-gradient(135deg, #EA580C 0%, #C2410C 100%);
        border-radius: 24px;
        padding: 24px 30px;
        color: #FFFFFF;
        margin-bottom: 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 14px 32px rgba(234, 88, 12, 0.22);
    }
    .ws-title {
        font-family: 'Fraunces', serif;
        font-size: 28px;
        font-weight: 800;
        color: #FFFFFF;
        margin: 0 0 4px 0;
    }
    .ws-meta {
        font-size: 13px;
        color: #FFEDD5;
    }
    .ws-decision {
        background: #FFFFFF;
        color: #C2410C;
        padding: 10px 18px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 13px;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
    }
    .metric-tile {
        background: #FFFFFF;
        border: 1.5px solid #FED7AA;
        border-radius: 20px;
        padding: 18px 20px;
        box-shadow: 0 6px 18px rgba(28, 25, 23, 0.03);
    }
    .mt-lbl {
        font-size: 12px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #78716C;
    }
    .mt-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 26px;
        font-weight: 700;
        color: #1C1917;
        margin: 6px 0 4px 0;
    }
    .mt-sub {
        font-size: 12px;
        color: #EA580C;
        font-weight: 600;
    }
    .card-panel {
        background: #FFFFFF;
        border: 1.5px solid #FDE68A;
        border-radius: 22px;
        padding: 22px 24px;
        margin-bottom: 18px;
        box-shadow: 0 6px 22px rgba(28, 25, 23, 0.03);
    }
    .cp-heading {
        font-family: 'Fraunces', serif;
        font-size: 19px;
        font-weight: 700;
        color: #1C1917;
        margin-bottom: 12px;
    }

    /* Classy Crens in Duty Co-Pilot */
    div[data-testid="stVerticalBlockBorderWrapper"]:has(.crens-anchor) {
        background: #FFFFFF !important;
        border: 2px solid #FDBA74 !important;
        border-radius: 26px !important;
        padding: 16px 18px 18px 18px !important;
        box-shadow: 0 18px 42px rgba(234, 88, 12, 0.12) !important;
    }
    .crens-topbar {
        background: linear-gradient(135deg, #1C1917 0%, #292524 100%);
        border-radius: 18px;
        padding: 14px 16px;
        margin-bottom: 12px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        color: #FFFFFF;
    }
    .crens-left {
        display: flex;
        align-items: center;
        gap: 12px;
    }
    .crens-monogram {
        width: 40px;
        height: 40px;
        border-radius: 12px;
        background: linear-gradient(135deg, #F97316 0%, #EA580C 100%);
        color: #FFFFFF;
        font-family: 'Fraunces', serif;
        font-weight: 800;
        font-size: 17px;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 12px rgba(249, 115, 22, 0.4);
    }
    .crens-title {
        font-family: 'Fraunces', serif;
        font-size: 17px;
        font-weight: 700;
        color: #FFFFFF;
        line-height: 1.15;
    }
    .crens-sub {
        font-size: 11px;
        color: #FDBA74;
        letter-spacing: 0.04em;
        font-weight: 600;
    }
    .crens-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(255,255,255,0.1);
        padding: 5px 10px;
        border-radius: 999px;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #BBF7D0;
    }
    .crens-pulse {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #22C55E;
        animation: pulseDot 1.8s infinite;
    }
    .chat-row-user {
        display: flex;
        justify-content: flex-end;
        margin: 10px 0;
    }
    .bubble-user {
        background: linear-gradient(135deg, #EA580C 0%, #C2410C 100%);
        color: #FFFFFF;
        padding: 11px 15px;
        border-radius: 18px 18px 4px 18px;
        font-size: 13px;
        line-height: 1.5;
        max-width: 86%;
        box-shadow: 0 6px 14px rgba(234, 88, 12, 0.18);
    }
    .chat-row-bot {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        margin: 12px 0;
    }
    .bot-tag {
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #C2410C;
        margin-bottom: 4px;
        padding-left: 4px;
    }
    .bubble-bot {
        background: #FFFBF5;
        border: 1px solid #FED7AA;
        border-left: 3.5px solid #EA580C;
        color: #1C1917;
        padding: 13px 15px;
        border-radius: 4px 18px 18px 18px;
        font-size: 13px;
        line-height: 1.58;
        width: 96%;
        box-shadow: 0 4px 12px rgba(28, 25, 23, 0.03);
    }

    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #EA580C 0%, #C2410C 100%) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 999px !important;
        padding: 14px 30px !important;
        font-size: 16px !important;
        font-weight: 700 !important;
        box-shadow: 0 10px 24px rgba(234, 88, 12, 0.30) !important;
    }
    div.stButton > button[kind="secondary"] {
        border-radius: 999px !important;
        border: 1.5px solid #FDBA74 !important;
        color: #C2410C !important;
        background: #FFF7ED !important;
        font-weight: 600 !important;
        font-size: 12px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def init_engines():
    return CreditScoringEngine(), RBIComplianceEngine()


def load_individual_dossiers() -> dict:
    dossiers = {}
    app_dir = Path("data/sample_applications")
    if app_dir.exists():
        for fp in sorted(app_dir.glob("*.json")):
            content = json.loads(fp.read_text(encoding="utf-8"))
            label = f"{content['applicant_id']} — {content['company_name']}"
            dossiers[label] = content
    return dossiers


def format_markdown_to_html(md_text: str) -> str:
    safe = html.escape(md_text)
    safe = re.sub(
        r"^### (.+)$",
        r"<div style='font-family:Fraunces,serif;font-weight:700;font-size:14px;color:#9A3412;margin-bottom:6px;'>\1</div>",
        safe,
        flags=re.M,
    )
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"\*(.+?)\*", r"<i>\1</i>", safe)
    safe = re.sub(
        r"`(.+?)`",
        r"<code style='background:#FFEDD5;color:#9A3412;padding:1px 5px;border-radius:4px;font-family:JetBrains Mono,monospace;font-size:11.5px;'>\1</code>",
        safe,
    )
    lines = safe.split("\n")
    out = []
    for ln in lines:
        if ln.startswith("- "):
            out.append(f"<div style='margin:3px 0 3px 8px;'>• {ln[2:]}</div>")
        elif ln.strip() == "":
            out.append("<div style='height:6px;'></div>")
        else:
            out.append(f"<div>{ln}</div>")
    return "".join(out)


def make_cash_chart(d: dict, shock_pct: float):
    labels = ["Base Cash Flow", f"Stressed (-{int(shock_pct*100)}%)", "Annual Debt Dues"]
    vals = [
        d["base_cash_available_lakhs"],
        d["stressed_cash_available_lakhs"],
        d["annual_debt_obligations_lakhs"],
    ]
    colors = ["#EA580C", "#FB923C", "#7C2D12"]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=vals,
            marker=dict(color=colors, cornerradius=10),
            text=[f"₹{v:,.1f}L" for v in vals],
            textposition="outside",
        )
    )
    fig.update_layout(
        height=260,
        margin=dict(l=10, r=10, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, tickfont=dict(size=12, color="#1C1917")),
        yaxis=dict(gridcolor="#FFEDD5", tickfont=dict(size=11, color="#78716C")),
    )
    return fig


def make_shap_chart(drivers: list):
    df = pd.DataFrame(drivers).iloc[::-1]
    colors = ["#DC2626" if v >= 0 else "#EA580C" for v in df["shap_impact"]]
    fig = go.Figure(
        go.Bar(
            x=df["shap_impact"],
            y=df["feature"],
            orientation="h",
            marker=dict(color=colors, cornerradius=8),
            text=[f"{v:+.3f}" for v in df["shap_impact"]],
            textposition="outside",
        )
    )
    fig.update_layout(
        height=260,
        margin=dict(l=10, r=40, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#FFEDD5", zeroline=True, zerolinecolor="#FDBA74"),
        yaxis=dict(showgrid=False, tickfont=dict(size=12, color="#1C1917")),
    )
    return fig


scorer, rag_engine = init_engines()
individual_dossiers = load_individual_dossiers()

if "step_page" not in st.session_state:
    st.session_state["step_page"] = 1
if "selected_app_data" not in st.session_state:
    first_key = list(individual_dossiers.keys())[0]
    st.session_state["selected_app_data"] = individual_dossiers[first_key]


# ==============================================================================
# PAGE 1: FULL-SCREEN ORANGE LANDING PAGE WITH FLOATING CASH/LOAN/COLLATERAL ICONS
# ==============================================================================
if st.session_state["step_page"] == 1:
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(135deg, #F97316 0%, #EA580C 52%, #C2410C 100%) !important;
            color: #FFFFFF !important;
            overflow-x: hidden;
        }
        .hero-canvas {
            position: relative;
            min-height: 74vh;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            text-align: center;
            padding: 40px 20px 10px 20px;
        }
        .float-icon {
            position: fixed;
            font-size: 46px;
            opacity: 0.22;
            user-select: none;
            pointer-events: none;
            filter: drop-shadow(0 8px 16px rgba(0,0,0,0.18));
        }
        .fi-1 { top: 10%; left: 7%;  animation: floatSlow 6s ease-in-out infinite; font-size: 54px; }
        .fi-2 { top: 16%; right: 9%; animation: floatReverse 7s ease-in-out infinite; font-size: 52px; }
        .fi-3 { top: 48%; left: 5%;  animation: floatReverse 8s ease-in-out infinite; font-size: 44px; }
        .fi-4 { top: 52%; right: 6%; animation: floatSlow 6.5s ease-in-out infinite; font-size: 48px; }
        .fi-5 { bottom: 14%; left: 13%; animation: floatSlow 7.5s ease-in-out infinite; font-size: 50px; }
        .fi-6 { bottom: 16%; right: 14%; animation: floatReverse 6.2s ease-in-out infinite; font-size: 46px; }
        .fi-7 { top: 24%; left: 26%; animation: floatReverse 9s ease-in-out infinite; font-size: 36px; }
        .fi-8 { bottom: 26%; right: 27%; animation: floatSlow 8.5s ease-in-out infinite; font-size: 38px; }

        .hero-pill {
            background: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.35);
            color: #FFFFFF;
            padding: 7px 18px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            margin-bottom: 22px;
            backdrop-filter: blur(6px);
        }
        .hero-main-title {
            font-family: 'Fraunces', Georgia, serif !important;
            font-size: 76px;
            font-weight: 800;
            color: #FFFFFF !important;
            line-height: 1.04;
            letter-spacing: -0.03em;
            margin: 0 0 20px 0;
            text-shadow: 0 10px 30px rgba(124, 45, 18, 0.25);
        }
        .hero-sub-desc {
            font-family: 'Space Grotesk', sans-serif !important;
            font-size: 20px;
            font-weight: 400;
            color: #FFF7ED !important;
            max-width: 650px;
            line-height: 1.6;
            margin: 0 auto 10px auto;
        }
        div.stButton > button[kind="primary"] {
            background: #FFFFFF !important;
            color: #EA580C !important;
            font-size: 22px !important;
            font-weight: 800 !important;
            padding: 16px 44px !important;
            border-radius: 999px !important;
            box-shadow: 0 16px 36px rgba(124, 45, 18, 0.32) !important;
        }
        </style>

        <div class="float-icon fi-1">💵</div>
        <div class="float-icon fi-2">🏦</div>
        <div class="float-icon fi-3">📜</div>
        <div class="float-icon fi-4">💎</div>
        <div class="float-icon fi-5">🪙</div>
        <div class="float-icon fi-6">🏛️</div>
        <div class="float-icon fi-7">🔑</div>
        <div class="float-icon fi-8">💼</div>

        <div class="hero-canvas">
            <div class="hero-pill">Commercial Credit Intelligence</div>
            <h1 class="hero-main-title">CreditLens AI</h1>
            <p class="hero-sub-desc">
                Precision corporate credit underwriting, cash-flow stress intelligence, and RBI regulatory diligence—engineered to turn complex borrower dossiers into decisive sanctions.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, center_btn, _ = st.columns([2.2, 1.2, 2.2])
    with center_btn:
        if st.button("Enter Studio  →", type="primary", use_container_width=True):
            st.session_state["step_page"] = 2
            st.rerun()


# ==============================================================================
# PAGE 2: BORROWER DOSSIER SELECTION STUDIO
# ==============================================================================
elif st.session_state["step_page"] == 2:
    st.markdown(
        """
        <div class="stepper-bar">
            <div class="sb-brand">CreditLens AI</div>
            <div class="sb-steps">
                <span class="step-pill">01 Welcome</span>
                <span>→</span>
                <span class="step-pill active">02 Borrower Dossier</span>
                <span>→</span>
                <span class="step-pill">03 Underwriting Workspace</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="studio-header">
            <div class="studio-kicker">Step 02 • Active Borrower Dossier</div>
            <h1 class="studio-title">Select or Configure Corporate Applicant</h1>
            <p class="studio-sub">Choose a pre-verified corporate dossier, upload a borrower JSON packet, or enter financials manually.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mode = st.radio(
        "Choose Intake Mode",
        ["📁  Saved Corporate Dossiers", "📤  Upload Company JSON", "✍️  Manual Financial Entry"],
        horizontal=True,
        label_visibility="collapsed",
    )

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    if "Saved Corporate" in mode:
        selected_label = st.selectbox(
            "Select Corporate Applicant Dossier",
            list(individual_dossiers.keys()),
        )
        chosen_data = individual_dossiers[selected_label]
        st.session_state["selected_app_data"] = chosen_data

        fin = chosen_data["financials_lakhs"]
        fac = chosen_data["facility_requested"]
        bur = chosen_data["bureau_and_audit"]

        st.markdown(
            f"""
            <div class="company-preview-card">
                <div class="cp-top">
                    <div>
                        <div class="cp-name">{chosen_data['company_name']}</div>
                        <div style="font-size:13px; color:#78716C; margin-top:2px;">
                            {chosen_data['applicant_id']} &nbsp;•&nbsp; CIN: {chosen_data['cin']} &nbsp;•&nbsp; {chosen_data['sector']}
                        </div>
                    </div>
                    <div class="cp-tag">CIBIL CMR-{bur['cibil_cmr']}</div>
                </div>
                <div class="cp-grid">
                    <div class="cp-stat">
                        <div class="cp-stat-lbl">Total Facility Ask</div>
                        <div class="cp-stat-val">₹{fac['total_facility_lakhs']:,.1f}L</div>
                    </div>
                    <div class="cp-stat">
                        <div class="cp-stat-lbl">FY26 Revenue</div>
                        <div class="cp-stat-val">₹{fin['revenue']:,.1f}L</div>
                    </div>
                    <div class="cp-stat">
                        <div class="cp-stat-lbl">Operating EBITDA</div>
                        <div class="cp-stat-val">₹{fin['ebitda']:,.1f}L</div>
                    </div>
                    <div class="cp-stat">
                        <div class="cp-stat-lbl">Tangible Net Worth</div>
                        <div class="cp-stat-val">₹{fin['tangible_net_worth']:,.1f}L</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    elif "Upload Company" in mode:
        st.markdown('<div class="card-panel">', unsafe_allow_html=True)
        uploaded = st.file_uploader("Drop Corporate Borrower Packet (.json)", type=["json"])
        if uploaded:
            chosen_data = json.loads(uploaded.getvalue().decode("utf-8"))
            st.session_state["selected_app_data"] = chosen_data
            st.success(f"Loaded **{chosen_data['company_name']}** ({chosen_data['applicant_id']}). Ready to proceed.")
        else:
            st.info("Upload a structured borrower JSON file from `data/sample_applications/` or your LOS export.")
        st.markdown("</div>", unsafe_allow_html=True)

    else:
        st.markdown('<div class="card-panel">', unsafe_allow_html=True)
        m1, m2, m3 = st.columns(3, gap="medium")
        with m1:
            comp_name = st.text_input("Legal Entity Name", "Horizon Logistics Pvt Ltd")
            sector = st.text_input("Industry Sector", "Supply Chain & Enterprise Services")
            cmr = st.slider("CIBIL Commercial Rank (CMR)", 1, 10, 3)
        with m2:
            rev = st.number_input("Revenue from Operations (₹ Lakhs)", value=1500.0)
            ebitda = st.number_input("Operating EBITDA (₹ Lakhs)", value=260.0)
            pat = st.number_input("Profit After Tax (₹ Lakhs)", value=140.0)
        with m3:
            curr_assets = st.number_input("Total Current Assets (₹ Lakhs)", value=520.0)
            curr_liab = st.number_input("Total Current Liabilities (₹ Lakhs)", value=280.0)
            tnw = st.number_input("Tangible Net Worth (₹ Lakhs)", value=550.0)

        f1, f2, f3 = st.columns(3, gap="medium")
        cc_ask = f1.number_input("Cash Credit Facility (₹ Lakhs)", value=200.0)
        tl_ask = f2.number_input("Capex Term Loan (₹ Lakhs)", value=300.0)
        rate = f3.number_input("Offered Interest Rate (%)", value=9.0)

        st.session_state["selected_app_data"] = {
            "applicant_id": "APP-MANUAL-01",
            "company_name": comp_name,
            "cin": "U63000MH2022PTC389100",
            "segment": "MSME - Mid-Corporate",
            "sector": sector,
            "facility_requested": {
                "cash_credit_lakhs": cc_ask,
                "term_loan_capex_lakhs": tl_ask,
                "total_facility_lakhs": cc_ask + tl_ask,
                "offered_interest_rate": rate / 100.0,
                "tenure_years": 5,
                "wc_purpose": "Working capital operations",
                "capex_purpose": "Infrastructure & fleet expansion",
            },
            "capital_structure": {
                "equity_lakhs": tnw,
                "cost_of_equity": 0.15,
                "existing_debt_lakhs": 150.0,
                "existing_cost_of_debt": 0.095,
                "tax_rate": 0.25,
            },
            "financials_lakhs": {
                "revenue": rev,
                "ebitda": ebitda,
                "depreciation": round(ebitda * 0.15, 1),
                "existing_interest": 14.0,
                "pat": pat,
                "current_assets": curr_assets,
                "inventory": round(curr_assets * 0.25, 1),
                "receivables": round(curr_assets * 0.50, 1),
                "cash": round(curr_assets * 0.25, 1),
                "current_liabilities": curr_liab,
                "total_outside_liabilities": curr_liab + 150.0,
                "tangible_net_worth": tnw,
            },
            "bureau_and_audit": {
                "cibil_cmr": cmr,
                "dpd_history": "Clean repayment track record",
                "auditor_qualification": False,
                "auditor_notes": "Unqualified audit report.",
                "litigation_count": 0,
                "litigation_details": [],
                "sector_news": ["Stable sector outlook"],
            },
        }
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
    nav_l, _, nav_r = st.columns([1.2, 2.5, 1.5])
    with nav_l:
        if st.button("←  Back to Intro", use_container_width=True):
            st.session_state["step_page"] = 1
            st.rerun()
    with nav_r:
        if st.button("Proceed to Underwriting  →", type="primary", use_container_width=True):
            st.session_state["step_page"] = 3
            st.rerun()


# ==============================================================================
# PAGE 3: UNDERWRITING WORKSPACE + CLASSY "CRENS IN DUTY" CO-PILOT
# ==============================================================================
elif st.session_state["step_page"] == 3:
    app_data = st.session_state["selected_app_data"]

    st.markdown(
        """
        <div class="stepper-bar">
            <div class="sb-brand">CreditLens AI</div>
            <div class="sb-steps">
                <span class="step-pill">01 Welcome</span>
                <span>→</span>
                <span class="step-pill">02 Borrower Dossier</span>
                <span>→</span>
                <span class="step-pill active">03 Underwriting Workspace</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    top_ctrl1, top_ctrl2, _ = st.columns([1.2, 1.5, 2.5])
    with top_ctrl1:
        if st.button("←  Change Borrower", use_container_width=True):
            st.session_state["step_page"] = 2
            st.rerun()
    with top_ctrl2:
        shock_pct = st.slider("Revenue Stress Shock (%)", 5, 30, 10) / 100.0

    spread_data = spread_financials(app_data, revenue_shock_pct=shock_pct)
    score_data = scorer.evaluate(spread_data)
    compliance_checks = rag_engine.audit(spread_data)
    covenants = generate_covenants(spread_data)
    narrative = draft_executive_note(spread_data, score_data)

    if st.session_state.get("active_applicant") != spread_data["applicant_id"]:
        st.session_state["active_applicant"] = spread_data["applicant_id"]
        st.session_state["crens_messages"] = [
            {
                "role": "assistant",
                "content": (
                    f"### Senior Underwriting Desk Ready\n"
                    f"Active dossier: **{spread_data['company_name']}** (`{spread_data['applicant_id']}`). "
                    "Ask me anything about **how this website works**, **charts & KPIs**, **P&L / net profit or loss**, **SHAP risk drivers**, **RBI norms**, or **banking terms**."
                ),
            }
        ]

    loan = spread_data["facility_requested"]
    d = spread_data["dues_vs_ability"]
    w = spread_data["wacc_analysis"]
    r = spread_data["ratios"]

    st.markdown(
        f"""
        <div class="ws-banner">
            <div>
                <h1 class="ws-title">{spread_data['company_name']}</h1>
                <div class="ws-meta">
                    {spread_data['applicant_id']} &nbsp;•&nbsp; CIN: {spread_data['cin']} &nbsp;•&nbsp;
                    Facility Ask: <b>₹{loan['total_facility_lakhs']:,.1f} Lakhs</b> ({loan['offered_interest_rate']*100:.2f}% p.a.)
                </div>
            </div>
            <div class="ws-decision">{score_data['decision']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4, gap="medium")
    with k1:
        st.markdown(
            f"""
            <div class="metric-tile">
                <div class="mt-lbl">Internal Credit Grade</div>
                <div class="mt-val">{score_data['internal_rating'].split(' ')[0]}</div>
                <div class="mt-sub">{score_data['internal_rating']} • CMR-{spread_data['bureau_and_audit']['cibil_cmr']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""
            <div class="metric-tile">
                <div class="mt-lbl">12M Default Probability</div>
                <div class="mt-val">{score_data['probability_of_default_pct']}%</div>
                <div class="mt-sub">Calibrated XGBoost PD</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""
            <div class="metric-tile">
                <div class="mt-lbl">Stressed DSCR (-{int(shock_pct*100)}%)</div>
                <div class="mt-val">{d['stressed_dscr']}x</div>
                <div class="mt-sub">Normal DSCR: {d['base_dscr']}x (Min 1.15x)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f"""
            <div class="metric-tile">
                <div class="mt-lbl">Post-Sanction WACC</div>
                <div class="mt-val">{w['wacc_post_loan_pct']}%</div>
                <div class="mt-sub">Pre-Loan: {w['wacc_pre_loan_pct']}% (-{int(w['wacc_delta_bps'])} bps)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

    ws_col, crens_col = st.columns([2.05, 1.15], gap="large")

    with ws_col:
        tab1, tab2, tab3, tab4 = st.tabs([
            "Financials & Cash Flow",
            "SHAP Risk Attribution",
            "RBI & Bureau Audit",
            "CAM Export & EWS",
        ])

        with tab1:
            c1, c2 = st.columns([1.15, 1.0], gap="medium")
            with c1:
                st.markdown('<div class="card-panel"><div class="cp-heading">Cash Flow vs. Debt Service</div>', unsafe_allow_html=True)
                st.plotly_chart(make_cash_chart(d, shock_pct), use_container_width=True, config={"displayModeBar": False})
                st.markdown("</div>", unsafe_allow_html=True)
            with c2:
                st.markdown('<div class="card-panel"><div class="cp-heading">Policy Ratio Benchmarks</div>', unsafe_allow_html=True)
                ratio_df = pd.DataFrame([
                    {"Ratio": "Current Ratio", "Value": f"{r['current_ratio']}x", "Norm": ">= 1.25x"},
                    {"Ratio": "Quick Ratio", "Value": f"{r['quick_ratio']}x", "Norm": ">= 0.90x"},
                    {"Ratio": "Post-Loan TOL/TNW", "Value": f"{r['post_loan_tol_tnw']}x", "Norm": "<= 2.50x"},
                    {"Ratio": "Interest Coverage", "Value": f"{r['interest_coverage_ratio']}x", "Norm": ">= 2.00x"},
                    {"Ratio": "EBITDA Margin", "Value": f"{r['ebitda_margin_pct']}%", "Norm": ">= 12.0%"},
                ])
                st.dataframe(ratio_df, use_container_width=True, hide_index=True)
                st.markdown("</div>", unsafe_allow_html=True)

        with tab2:
            st.markdown('<div class="card-panel"><div class="cp-heading">XGBoost Feature Attribution (SHAP)</div>', unsafe_allow_html=True)
            st.plotly_chart(make_shap_chart(score_data["top_shap_drivers"]), use_container_width=True, config={"displayModeBar": False})
            shap_df = pd.DataFrame(score_data["top_shap_drivers"]).rename(
                columns={"feature": "Feature", "value": "Observed", "shap_impact": "SHAP Impact", "direction": "Effect"}
            )
            st.dataframe(shap_df, use_container_width=True, hide_index=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with tab3:
            st.markdown('<div class="card-panel"><div class="cp-heading">RBI Master Directions Compliance Audit</div>', unsafe_allow_html=True)
            audit_df = pd.DataFrame([
                {"Domain": c["area"], "Status": c["status"], "Finding": c["finding"], "Citation": c["citation"]}
                for c in compliance_checks
            ])
            st.dataframe(audit_df, use_container_width=True, hide_index=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with tab4:
            st.markdown('<div class="card-panel"><div class="cp-heading">Credit Appraisal Memo (CAM) & Covenants</div>', unsafe_allow_html=True)
            edited_note = st.text_area("Executive Appraisal Summary", value=narrative, height=100)
            st.dataframe(pd.DataFrame([{"Sanction Covenant": c} for c in covenants]), use_container_width=True, hide_index=True)

            Path("outputs").mkdir(exist_ok=True)
            pdf_file = f"outputs/{spread_data['applicant_id']}_{spread_data['company_name'].replace(' ', '_')}_CAM.pdf"
            export_cam_pdf(spread_data, score_data, compliance_checks, covenants, edited_note, pdf_file)

            b1, b2, b3 = st.columns([1.5, 1, 1])
            with b1:
                with open(pdf_file, "rb") as f:
                    st.download_button(
                        "Download CAM PDF",
                        data=f,
                        file_name=Path(pdf_file).name,
                        mime="application/pdf",
                        type="primary",
                        use_container_width=True,
                    )
            if b2.button("Route to Committee", use_container_width=True):
                st.success("Queued for Sanctioning Committee.")
            if b3.button("Escalate to Risk", use_container_width=True):
                st.warning("Referred to Risk & Legal.")

            st.divider()
            st.markdown("**Post-Disbursement Early Warning System (EWS)**")
            variance = st.slider("Monthly Escrow Cash Inflow Variance (%)", -40, 20, -5)
            if variance <= -20:
                st.error(f"EWS BREACH: Cash inflows contracted by {abs(variance)}%. Drawing power freeze triggered.")
            else:
                st.info(f"EWS NORMAL: Cash inflow variance ({variance}%) within sanctioned tolerance.")
            st.markdown("</div>", unsafe_allow_html=True)

    # --- CLASSY UNIFIED "CRENS IN DUTY" CO-PILOT PANEL ---
    with crens_col:
        with st.container(border=True):
            st.markdown(
                """
                <div class="crens-anchor"></div>
                <div class="crens-topbar">
                    <div class="crens-left">
                        <div class="crens-monogram">C</div>
                        <div>
                            <div class="crens-title">Crens in Duty</div>
                            <div class="crens-sub">SENIOR CREDIT INTELLIGENCE</div>
                        </div>
                    </div>
                    <div class="crens-status">
                        <span class="crens-pulse"></span> ON DUTY
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            qp1, qp2, qp3 = st.columns(3, gap="small")
            quick_ask = None
            if qp1.button("Site Guide", use_container_width=True):
                quick_ask = "How does this website work and what is on each page?"
            if qp2.button("Full Brief", use_container_width=True):
                quick_ask = "Give me a full overview of this company"
            if qp3.button("P&L & SHAP", use_container_width=True):
                quick_ask = "Why did it get this PD score and SHAP drivers?"

            msg_box = st.container(height=390, border=False)
            with msg_box:
                bubbles_html = []
                for m in st.session_state["crens_messages"]:
                    if m["role"] == "user":
                        bubbles_html.append(
                            f'<div class="chat-row-user"><div class="bubble-user">{html.escape(m["content"])}</div></div>'
                        )
                    else:
                        formatted = format_markdown_to_html(m["content"])
                        bubbles_html.append(
                            f'<div class="chat-row-bot"><div class="bot-tag">Crens in Duty</div><div class="bubble-bot">{formatted}</div></div>'
                        )
                st.markdown("".join(bubbles_html), unsafe_allow_html=True)

            typed_q = st.chat_input("Ask Crens about site, financials, charts, RBI...")
            final_q = quick_ask or typed_q
            if final_q:
                st.session_state["crens_messages"].append({"role": "user", "content": final_q})
                ans = answer_crens_query(
                    final_q,
                    app_data,
                    spread_data,
                    score_data,
                    compliance_checks,
                    covenants,
                    shock_pct,
                )
                st.session_state["crens_messages"].append({"role": "assistant", "content": ans})
                st.rerun()