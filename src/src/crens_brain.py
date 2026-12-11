import re


BANKING_GLOSSARY = {
    "dscr": (
        "**Debt Service Coverage Ratio (DSCR)** measures cash flow available to pay current debt obligations:\n"
        "- **Formula:** `(PAT + Depreciation + Interest) / (Annual Principal + Annual Interest)`\n"
        "- **Policy Floor:** `>= 1.25x` in Base Case and `>= 1.15x` under Revenue Stress. Below `1.15x` signals cash-flow strain."
    ),
    "tol/tnw": (
        "**Total Outside Liabilities to Tangible Net Worth (TOL/TNW)** measures total leverage against promoter equity:\n"
        "- **Pre-Loan Norm:** `<= 2.00x` | **Post-Sanction Norm:** `<= 2.50x`. Higher ratios mean creditors bear more risk than owners."
    ),
    "wacc": (
        "**Weighted Average Cost of Capital (WACC)** blends after-tax cost of debt and cost of equity:\n"
        "- Adding lower-cost bank debt (`~8.5%–10.5%` pre-tax, tax-shielded at `25%`) reduces WACC relative to `15%` equity, improving project NPV."
    ),
    "cmr": (
        "**CIBIL Commercial Rank (CMR-1 to CMR-10)** scores MSME/corporate creditworthiness:\n"
        "- **CMR-1 to CMR-3:** Prime / Low Risk | **CMR-4 to CMR-6:** Moderate Risk | **CMR-7 to CMR-10:** High Risk / Sub-prime (triggers stricter covenants or decline)."
    ),
    "shap": (
        "**SHAP (SHapley Additive exPlanations)** decomposes the XGBoost Probability of Default (PD) into exact feature contributions:\n"
        "- **Negative SHAP (`-`):** Reduces default probability (credit strength).\n"
        "- **Positive SHAP (`+`):** Increases default probability (risk driver)."
    ),
    "mpbf": (
        "**Maximum Permissible Bank Finance (MPBF / Turnover Method)** under RBI working capital norms:\n"
        "- Typically `20%` of projected annual turnover for MSMEs (with `5%` promoter margin), ring-fenced against paid inventory and `<90-day` receivables."
    ),
    "ews": (
        "**Early Warning System (EWS)** monitors post-disbursement account conduct:\n"
        "- Tracks monthly escrow/GST cash inflows against projections; a `>= 20%` drop triggers automated drawing power freeze and special mention review."
    ),
    "cam": (
        "**Credit Appraisal Memorandum (CAM)** is the formal underwriting dossier placed before the Credit Sanctioning Committee covering borrower profile, financial spreads, ratio benchmarks, SHAP risk rating, RBI compliance, and sanction covenants."
    ),
    "current ratio": (
        "**Current Ratio** (`Current Assets / Current Liabilities`) measures short-term liquidity. Commercial credit policy requires `>= 1.25x`."
    ),
    "quick ratio": (
        "**Quick Ratio (Acid-Test)** (`(Current Assets - Inventory) / Current Liabilities`) tests immediate liquidity without relying on stock liquidation (`>= 0.90x` benchmark)."
    ),
    "icr": (
        "**Interest Coverage Ratio (ICR)** (`EBITDA / Total Interest`) measures operating cushion to service interest (`>= 2.00x` policy floor)."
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

    is_definition_ask = any(
        phrase in q for phrase in ["what is", "what does", "define", "meaning of", "explain term", "how is", "formula"]
    )
    if is_definition_ask:
        for term, explanation in BANKING_GLOSSARY.items():
            if term in q or (term == "tol/tnw" and ("leverage" in q or "tol" in q)) or (term == "icr" and "interest coverage" in q):
                return f"### Term Guide: {term.upper()}\n{explanation}"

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
            f"- **Operating EBITDA:** `₹{fin['ebitda']:,.1f} Lakhs` (**{ebitda_m}%** margin vs `12.0%` benchmark)\n"
            f"- **Depreciation & Amortization:** `₹{fin['depreciation']:,.1f} Lakhs`\n"
            f"- **Existing Finance Cost:** `₹{fin['existing_interest']:,.1f} Lakhs` (ICR: `{r['interest_coverage_ratio']}x`)\n"
            f"- **Profit After Tax (PAT):** `₹{fin['pat']:,.1f} Lakhs` (`{pat_m}%`)\n\n"
            f"{loss_note}"
        )

    if any(k in q for k in ["balance sheet", "asset", "liabilit", "inventory", "receivable", "cash", "net worth", "tnw", "equity", "working capital", "liquidity", "current ratio", "quick ratio"]):
        return (
            f"### Balance Sheet & Liquidity — {comp}\n"
            f"- **Total Current Assets:** `₹{fin['current_assets']:,.1f}L` *(Cash: `₹{fin['cash']:,.1f}L` | Receivables: `₹{fin['receivables']:,.1f}L` | Inventory: `₹{fin['inventory']:,.1f}L`)*\n"
            f"- **Total Current Liabilities:** `₹{fin['current_liabilities']:,.1f}L`\n"
            f"- **Tangible Net Worth (TNW):** `₹{fin['tangible_net_worth']:,.1f}L` | **Total Outside Liabilities:** `₹{fin['total_outside_liabilities']:,.1f}L`\n"
            f"- **Current Ratio:** `{r['current_ratio']}x` (`>= 1.25x` norm) | **Quick Ratio:** `{r['quick_ratio']}x` (`>= 0.90x` norm)\n"
            f"- **Leverage (TOL/TNW):** Pre-loan `{r['pre_loan_tol_tnw']}x` → Post-loan `{r['post_loan_tol_tnw']}x` (`<= 2.50x` norm)"
        )

    if any(k in q for k in ["loan", "facility", "cc", "cash credit", "term loan", "capex", "rate", "interest rate", "tenure", "purpose", "wacc", "cost of capital", "ask"]):
        return (
            f"### Credit Facility & Capital Structure — {comp}\n"
            f"- **Total Facility Requested:** **₹{loan['total_facility_lakhs']:,.1f} Lakhs** at **{loan['offered_interest_rate']*100:.2f}% p.a.** for **{loan['tenure_years']} years**\n"
            f"- **Working Capital (Cash Credit):** `₹{loan['cash_credit_lakhs']:,.1f}L` — *{loan.get('wc_purpose', 'Working capital cycle')}*\n"
            f"- **Capex Term Loan:** `₹{loan['term_loan_capex_lakhs']:,.1f}L` — *{loan.get('capex_purpose', 'Fixed asset expansion')}*\n"
            f"- **Existing Debt:** `₹{cap['existing_debt_lakhs']:,.1f}L` (at `{cap['existing_cost_of_debt']*100:.2f}%`) | **Promoter Equity:** `₹{cap['equity_lakhs']:,.1f}L`\n"
            f"- **WACC Optimization:** Shifts from `{w['wacc_pre_loan_pct']}%` pre-loan to **{w['wacc_post_loan_pct']}%** post-sanction (`-{int(w['wacc_delta_bps'])} bps` tax-shield benefit)"
        )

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

    if any(k in q for k in ["rbi", "compliance", "circular", "norm", "legal", "litigation", "audit", "auditor", "cibil", "bureau", "dpd", "news", "sector"]):
        rbi_md = "\n".join([f"- **{c['area']}** [`{c['status']}`]: {c['finding']} *({c['citation']})*" for c in checks])
        lit_str = "; ".join(b["litigation_details"]) if b["litigation_details"] else "No pending litigation or tax disputes."
        news_str = "; ".join(b.get("sector_news", ["No adverse sector alerts."]))
        return (
            f"### Regulatory, Bureau & Legal Diligence — {comp}\n"
            f"- **CIBIL Commercial Rank:** `CMR-{b['cibil_cmr']}` ({b['dpd_history']})\n"
            f"- **Statutory Auditor:** `{'QUALIFIED' if b['auditor_qualification'] else 'UNQUALIFIED'}` — {b['auditor_notes']}\n"
            f"- **Litigation (`{b['litigation_count']}`):** {lit_str}\n"
            f"- **Sector Intelligence:** {news_str}\n\n"
            f"**RBI Master Directions Audit:**\n{rbi_md}"
        )

    if any(k in q for k in ["covenant", "condition", "mitigat", "sanction", "ews", "cam", "freeze", "ring-fenc"]):
        cov_md = "\n".join([f"- {c}" for c in covenants])
        return (
            f"### Sanction Covenants & EWS Triggers — {comp}\n"
            f"**Mandatory Conditions Precedent & Ongoing Covenants:**\n{cov_md}\n\n"
            f"**Post-Disbursement EWS Rule:** Automated drawing power freeze if monthly escrow/GST inflows contract by `>= 20%`."
        )

    if any(k in q for k in ["everything", "overview", "summary", "profile", "company", "about", "all", "full", "detail", "cin", "segment"]):
        return (
            f"### Complete Dossier Brief — {comp} (`{app_id}`)\n"
            f"- **Corporate Identity:** CIN `{spread['cin']}` | Segment: `{app_data.get('segment', 'MSME')}` | Sector: `{spread['sector']}`\n"
            f"- **Facility Ask:** `₹{loan['total_facility_lakhs']:,.1f}L` (`₹{loan['cash_credit_lakhs']}L` CC + `₹{loan['term_loan_capex_lakhs']}L` TL @ `{loan['offered_interest_rate']*100:.2f}%`)\n"
            f"- **Financial Snapshot:** Revenue `₹{fin['revenue']:,.1f}L` | EBITDA `₹{fin['ebitda']:,.1f}L` (`{r['ebitda_margin_pct']}%`) | PAT `₹{fin['pat']:,.1f}L` | TNW `₹{fin['tangible_net_worth']:,.1f}L`\n"
            f"- **Risk & Coverage:** Grade **{score['internal_rating']}** | PD **{score['probability_of_default_pct']}%** | Base DSCR `{d['base_dscr']}x` | Stressed DSCR `{d['stressed_dscr']}x` | `CMR-{b['cibil_cmr']}`\n"
            f"- **Recommendation:** **{score['decision']}**"
        )

    for term, explanation in BANKING_GLOSSARY.items():
        if re.search(rf"\b{re.escape(term)}\b", q):
            return f"### Term Guide: {term.upper()}\n{explanation}"

    return (
        f"**Crens in Duty** is synced with **{comp}** (`{app_id}` | Grade **{score['internal_rating']}** | PD **{score['probability_of_default_pct']}%**).\n\n"
        "You can ask me anything across:\n"
        "- **Full Company Brief:** *\"Give me a full overview of this company\"*\n"
        "- **P&L, Margins & Losses:** *\"Analyze revenue, EBITDA, and net profit/loss\"*\n"
        "- **Balance Sheet & Liquidity:** *\"Break down working capital, inventory, and leverage\"*\n"
        "- **Risk, SHAP & Stress DSCR:** *\"Why did it get this PD score and stressed DSCR?\"*\n"
        "- **RBI, CIBIL & Legal:** *\"Check RBI compliance, CIBIL CMR, and litigation\"*\n"
        "- **Banking Terms:** *\"What is DSCR, TOL/TNW, MPBF, or WACC?\"*"
    )