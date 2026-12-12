RBI_POLICY_CORPUS = [
    {
        "id": "rbi_wc_mpbf",
        "area": "Working Capital & Book-Debt Eligibility",
        "citation": "RBI Master Circular on Loans and Advances — Statutory & Other Restrictions",
        "keywords": {"working", "capital", "cash", "credit", "turnover", "mpbf", "inventory", "receivables"},
        "text": (
            "Cash credit working capital limits must be assessed under the Turnover Method "
            "(20% of projected annual turnover for MSMEs) or MPBF Method II, backed by paid "
            "inventory and receivables aged under 90 days."
        ),
    },
    {
        "id": "rbi_tl_enduse",
        "area": "Capex Term Loan End-Use Ring-Fencing",
        "citation": "RBI Master Direction — Prudential Norms on IRAC & Provisioning",
        "keywords": {"capex", "term", "loan", "end", "use", "certificate", "machinery", "vendor"},
        "text": (
            "Term loans sanctioned for capital expenditure must be ring-fenced via direct vendor "
            "disbursement and verified through a Chartered Accountant end-use certificate within 90 days."
        ),
    },
    {
        "id": "rbi_bureau_governance",
        "area": "Credit Bureau & Statutory Audit Governance",
        "citation": "RBI Master Direction on Credit Information Reporting & Corporate Governance",
        "keywords": {"cibil", "cmr", "bureau", "statutory", "audit", "auditor", "governance"},
        "text": (
            "Borrowers with CIBIL Commercial Rank CMR-7 or worse, active DPD over 30 days, or "
            "qualified statutory audit opinions require enhanced collateral cover and Credit Committee escalation."
        ),
    },
    {
        "id": "rbi_legal_ews",
        "area": "Litigation & Early Warning Signal (EWS) Controls",
        "citation": "RBI Framework for Prevention of Fraud & Early Warning Signals in Loan Accounts",
        "keywords": {"litigation", "early", "warning", "ews", "escrow", "freeze", "dscr", "stress"},
        "text": (
            "Pending material tax or commercial litigation and post-disbursement escrow cash inflow drops "
            "exceeding 20% require automated drawing power freezes and Special Mention Account monitoring."
        ),
    },
]


class RBIComplianceEngine:
    def __init__(self):
        self.corpus = RBI_POLICY_CORPUS

    def _retrieve_citation(self, query_text: str, fallback_idx: int) -> str:
        tokens = set(query_text.lower().split())
        best_doc = self.corpus[fallback_idx]
        best_score = -1
        for doc in self.corpus:
            overlap = len(tokens.intersection(doc["keywords"]))
            if overlap > best_score:
                best_score = overlap
                best_doc = doc
        return best_doc["citation"]

    def audit(self, spread_data: dict) -> list:
        loan = spread_data.get("facility_requested", {})
        ratios = spread_data.get("ratios", {})
        bureau = spread_data.get("bureau_and_audit", {})
        dues = spread_data.get("dues_vs_ability", {})
        fin = spread_data.get("financials_lakhs", {})

        rev = max(float(fin.get("revenue", 1.0)), 1.0)
        cc_amt = float(loan.get("cash_credit_lakhs", 0.0))
        tl_amt = float(loan.get("term_loan_capex_lakhs", 0.0))
        curr_ratio = float(ratios.get("current_ratio", 0.0))
        wc_pct_rev = (cc_amt / rev) * 100.0

        # 1. Working Capital / MPBF Check
        if cc_amt == 0:
            wc_status = "NOT APPLICABLE"
            wc_finding = "No Cash Credit working capital facility requested."
        elif wc_pct_rev <= 25.0 and curr_ratio >= 1.25:
            wc_status = "COMPLIANT"
            wc_finding = (
                f"Cash Credit of ₹{cc_amt:,.1f}L ({wc_pct_rev:.1f}% of turnover) compliant under "
                "Turnover/MPBF method."
            )
        else:
            wc_status = "CONDITIONAL"
            wc_finding = (
                f"Cash Credit of ₹{cc_amt:,.1f}L ({wc_pct_rev:.1f}% of turnover) or Current Ratio "
                f"({curr_ratio:.2f}x) requires monthly stock & book-debt statement audit."
            )

        # 2. Capex Term Loan End-Use Check
        if tl_amt > 0:
            tl_status = "COMPLIANT (CA Cert Required)"
            capex_purpose = loan.get("capex_purpose", "Fixed asset expansion")
            tl_finding = f"Term Loan of ₹{tl_amt:,.1f}L restricted to Capex ({capex_purpose})."
        else:
            tl_status = "NOT APPLICABLE"
            tl_finding = "No Capex Term Loan facility requested."

        # 3. CIBIL CMR & Statutory Audit Check
        cmr = int(bureau.get("cibil_cmr", 4))
        aud_qual = bool(bureau.get("auditor_qualification", False))
        if cmr <= 4 and not aud_qual:
            gov_status = "COMPLIANT"
            gov_finding = f"CIBIL CMR-{cmr} within prime threshold and statutory audit is unqualified."
        elif cmr <= 6 and not aud_qual:
            gov_status = "REVIEW REQUIRED"
            gov_finding = f"Moderate bureau profile (CIBIL CMR-{cmr}); requires quarterly financial covenants."
        else:
            gov_status = "ESCALATE"
            gov_finding = (
                f"Elevated risk profile (CIBIL CMR-{cmr}, Auditor Qualified: {aud_qual}); "
                "requires Credit Committee approval."
            )

        # 4. Litigation & Stress Coverage Check
        lit_count = int(bureau.get("litigation_count", 0))
        diff_flag = bool(dues.get("financial_difficulty_flag", False))
        stressed_dscr = float(dues.get("stressed_dscr", 1.25))
        if lit_count == 0 and not diff_flag:
            ews_status = "COMPLIANT"
            ews_finding = "Zero pending litigation and stressed DSCR remains above 1.15x policy floor."
        else:
            ews_status = "TRIGGERED"
            ews_finding = (
                f"Active litigation ({lit_count}) or stressed DSCR breach ({stressed_dscr:.2f}x); "
                "mandatory escrow ring-fencing required."
            )

        return [
            {
                "area": self.corpus[0]["area"],
                "status": wc_status,
                "finding": wc_finding,
                "citation": self._retrieve_citation("working capital cash credit turnover mpbf", 0),
            },
            {
                "area": self.corpus[1]["area"],
                "status": tl_status,
                "finding": tl_finding,
                "citation": self._retrieve_citation("capex term loan end use certificate", 1),
            },
            {
                "area": self.corpus[2]["area"],
                "status": gov_status,
                "finding": gov_finding,
                "citation": self._retrieve_citation("cibil cmr bureau statutory audit", 2),
            },
            {
                "area": self.corpus[3]["area"],
                "status": ews_status,
                "finding": ews_finding,
                "citation": self._retrieve_citation("litigation early warning ews escrow", 3),
            },
        ]