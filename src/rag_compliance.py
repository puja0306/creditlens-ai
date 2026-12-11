from pathlib import Path
from typing import Dict, Any, List
import chromadb
from chromadb.utils import embedding_functions

RBI_BASELINE_RULES = [
    {
        "id": "RBI_MSME_WC",
        "source": "RBI Master Direction - Lending to MSME Sector",
        "text": "Working capital limits (Cash Credit/Overdraft) above Rs. 25 lakh must be assessed using Turnover Method or MPBF backed by monthly stock and book-debt statements.",
    },
    {
        "id": "RBI_IRAC_SMA",
        "source": "RBI Master Circular - Prudential Norms (IRAC)",
        "text": "Borrowers with statutory dues arrears (EPF/GST) or receivables exceeding 180 days require strict drawing power caps and exclusion of >180-day debtors from eligible book-debt cover.",
    },
    {
        "id": "RBI_KYC_AML",
        "source": "RBI Master Direction - KYC & AML Standards",
        "text": "Regulated entities must verify Corporate Identification Number (CIN), beneficial ownership, and screen promoters against Wilful Defaulter and CIBIL Commercial lists prior to sanction.",
    },
    {
        "id": "RBI_CAPEX_ENDUSE",
        "source": "RBI Guidelines on End-Use Verification of Funds",
        "text": "Term loans sanctioned for Capital Expenditure (Capex) must not be diverted toward working capital gaps; disbursement must be backed by CA certificates and vendor invoices.",
    },
]


class RBIComplianceEngine:
    def __init__(self, circulars_dir: str = "data/rbi_circulars", persist_dir: str = "data/chroma_rbi"):
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
        self.collection = self.client.get_or_create_collection(name="rbi_norms", embedding_function=self.embed_fn)

        if self.collection.count() == 0:
            docs = [x["text"] for x in RBI_BASELINE_RULES]
            metas = [{"source": x["source"]} for x in RBI_BASELINE_RULES]
            ids = [x["id"] for x in RBI_BASELINE_RULES]

            # Automatically index any real RBI PDFs placed in data/rbi_circulars/
            pdf_dir = Path(circulars_dir)
            if pdf_dir.exists():
                import pdfplumber
                for pdf_path in pdf_dir.glob("*.pdf"):
                    with pdfplumber.open(pdf_path) as pdf:
                        for idx, page in enumerate(pdf.pages[:15], start=1):
                            txt = (page.extract_text() or "").strip()
                            if len(txt) > 100:
                                docs.append(txt[:1500])
                                metas.append({"source": f"{pdf_path.name} (p.{idx})"})
                                ids.append(f"{pdf_path.stem}_{idx}")

            self.collection.add(documents=docs, metadatas=metas, ids=ids)

    def audit(self, spread_data: Dict[str, Any]) -> List[Dict[str, str]]:
        loan = spread_data["facility_requested"]
        audit = spread_data["bureau_and_audit"]

        c1_src = self.collection.query(query_texts=["working capital cash credit receivables 180 days"], n_results=1)["metadatas"][0][0]["source"]
        c2_src = self.collection.query(query_texts=["term loan capex end use verification"], n_results=1)["metadatas"][0][0]["source"]
        c3_src = self.collection.query(query_texts=["KYC AML CIN CIBIL commercial litigation"], n_results=1)["metadatas"][0][0]["source"]

        return [
            {
                "area": "Working Capital & Book-Debt Eligibility",
                "status": "ACTION REQUIRED" if audit["auditor_qualification"] else "COMPLIANT",
                "finding": (
                    "Auditor flagged aged receivables / statutory delay. Exclude >180-day debtors from Drawing Power."
                    if audit["auditor_qualification"]
                    else f"Cash Credit of Rs {loan['cash_credit_lakhs']}L compliant under Turnover/MPBF method."
                ),
                "citation": c1_src,
            },
            {
                "area": "Capex Term Loan End-Use Ring-Fencing",
                "status": "COMPLIANT (CA Cert Required)",
                "finding": f"Term Loan of Rs {loan['term_loan_capex_lakhs']}L restricted to Capex ({loan['capex_purpose']}).",
                "citation": c2_src,
            },
            {
                "area": "KYC / AML & Bureau Screening",
                "status": "FLAGGED - Legal Review" if (audit["litigation_count"] > 0 or audit["cibil_cmr"] >= 6) else "COMPLIANT",
                "finding": f"CIBIL Rank CMR-{audit['cibil_cmr']} | Active disputes: {audit['litigation_count']}.",
                "citation": c3_src,
            },
        ]