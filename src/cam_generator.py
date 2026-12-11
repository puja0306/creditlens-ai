import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from fpdf import FPDF


def _clean_pdf_text(text: str) -> str:
    """Replaces Unicode punctuation with Latin-1 safe equivalents."""
    return (
        str(text)
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("₹", "Rs ")
    )


def generate_covenants(spread_data: Dict[str, Any]) -> List[str]:
    covenants = [
        "1. Financial Covenant: Maintain minimum DSCR >= 1.25x and Current Ratio >= 1.20x tested semi-annually.",
        "2. Reporting Covenant: Submit monthly Stock & Book-Debt statements by the 10th of every month for Cash Credit Drawing Power.",
        "3. End-Use Covenant: Term Loan disbursements released directly to vendors against CA-certified milestone invoices.",
    ]
    if spread_data["ratios"]["post_loan_tol_tnw"] > 2.2:
        covenants.append("4. Leverage Cap: Existing unsecured promoter loans to remain subordinated to bank facilities.")
    if spread_data["dues_vs_ability"]["financial_difficulty_flag"]:
        covenants.append("5. DSRA & Collateral: Maintain Debt Service Reserve Account (DSRA) for 2 quarters + 100% collateral cover.")
    if spread_data["bureau_and_audit"]["litigation_count"] > 0:
        covenants.append("6. Legal Condition Precedent: Provide closure/settlement proof for active vendor disputes prior to drawdown.")
    return covenants


def draft_executive_note(spread_data: Dict[str, Any], score_data: Dict[str, Any]) -> str:
    loan = spread_data["facility_requested"]
    dues = spread_data["dues_vs_ability"]
    wacc = spread_data["wacc_analysis"]
    return (
        f"{spread_data['company_name']} (CIN: {spread_data['cin']}) has applied for a composite credit facility of "
        f"Rs {loan['total_facility_lakhs']} Lakhs (Cash Credit: Rs {loan['cash_credit_lakhs']}L; Term Loan: Rs {loan['term_loan_capex_lakhs']}L) "
        f"at {loan['offered_interest_rate']*100:.2f}% p.a., reducing borrower WACC from {wacc['wacc_pre_loan_pct']}% to {wacc['wacc_post_loan_pct']}%. "
        f"Automated PD scoring ({score_data['probability_of_default_pct']}% PD, Grade: {score_data['internal_rating']}) and "
        f"stress testing (Base DSCR: {dues['base_dscr']}x; Stressed DSCR: {dues['stressed_dscr']}x) classify the proposal as: {score_data['decision']}."
    )


def export_cam_pdf(
    spread_data: Dict[str, Any],
    score_data: Dict[str, Any],
    checks: List[Dict[str, str]],
    covenants: List[str],
    narrative: str,
    out_path: str,
) -> str:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    usable_w = pdf.epw

    def write_heading(title: str):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(usable_w, 8, _clean_pdf_text(title), new_x="LMARGIN", new_y="NEXT")

    def write_body(text: str):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(usable_w, 6, _clean_pdf_text(text), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(usable_w, 10, "CREDITLENS AI - COMMERCIAL CREDIT APPRAISAL MEMO (CAM)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(
        usable_w,
        6,
        _clean_pdf_text(f"Applicant ID: {spread_data['applicant_id']} | Date: {datetime.now().strftime('%d-%b-%Y %H:%M')}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    write_heading(f"1. Executive Summary: {spread_data['company_name']}")
    write_body(narrative)
    pdf.ln(3)

    write_heading("2. Financial Spread, WACC & Dues vs. Repayment Ability")
    r, d, w = spread_data["ratios"], spread_data["dues_vs_ability"], spread_data["wacc_analysis"]
    for line in [
        f"- Current Ratio: {r['current_ratio']}x | Quick Ratio: {r['quick_ratio']}x | Post-Loan TOL/TNW: {r['post_loan_tol_tnw']}x",
        f"- ICR: {r['interest_coverage_ratio']}x | EBITDA Margin: {r['ebitda_margin_pct']}% | WACC: {w['wacc_pre_loan_pct']}% -> {w['wacc_post_loan_pct']}%",
        f"- Annual Debt Dues: Rs {d['annual_debt_obligations_lakhs']}L | Base DSCR: {d['base_dscr']}x | Stressed DSCR: {d['stressed_dscr']}x",
    ]:
        write_body(line)
    pdf.ln(3)

    write_heading(f"3. Risk Grade & SHAP Explainability: {score_data['internal_rating']} (PD: {score_data['probability_of_default_pct']}%)")
    for drv in score_data["top_shap_drivers"]:
        write_body(f"- {drv['feature']} = {drv['value']} ({drv['direction']}, SHAP: {drv['shap_impact']:+.3f})")
    pdf.ln(3)

    write_heading("4. RBI Regulatory Compliance Audit")
    for chk in checks:
        write_body(f"[{chk['status']}] {chk['area']}: {chk['finding']} (Ref: {chk['citation']})")
    pdf.ln(3)

    write_heading("5. Recommended Sanctions Covenants")
    for cov in covenants:
        write_body(cov)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    pdf.output(out_path)
    return out_path


if __name__ == "__main__":
    from spreader import spread_financials
    from scoring_model import CreditScoringEngine
    from rag_compliance import RBIComplianceEngine

    raw = json.loads(Path("data/sample_applications/applicant_alpha_prime.json").read_text())
    spread = spread_financials(raw)
    score = CreditScoringEngine().evaluate(spread)
    checks = RBIComplianceEngine().audit(spread)
    covs = generate_covenants(spread)
    note = draft_executive_note(spread, score)
    out = export_cam_pdf(spread, score, checks, covs, note, "outputs/Alpha_TechSystems_CAM.pdf")
    print("CAM PDF generated successfully at:", out)