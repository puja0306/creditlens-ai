# CreditLens AI — Commercial Credit Underwriting Workstation

An end-to-end AI/ML commercial credit underwriting platform built for MSME and mid-corporate lending.

## Core Capabilities
- **Automated Financial Spreading & Stress Testing:** Computes liquidity, leverage, DSCR, and post-sanction WACC under simulated revenue contraction shocks.
- **Explainable Default Risk Scoring:** Calibrated XGBoost 12-month Probability of Default (PD) paired with SHAP feature attribution.
- **RBI Regulatory & Bureau Diligence:** Semantic policy verification against RBI Master Directions alongside CIBIL Commercial Rank (CMR), auditor, and litigation checks.
- **CAM PDF Synthesis & EWS:** Generates Credit Appraisal Memorandums (CAM) with triggered sanction covenants and post-disbursement Early Warning System (EWS) monitoring.
- **Crens in Duty Co-Pilot:** Interactive underwriting assistant trained on the live borrower dossier, P&L/margins, regulatory norms, and commercial banking terminology.

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
### 3. Push These Updates to GitHub
Run these three commands in your VS Code terminal whenever you add or edit files:
```cmd
git add .
git commit -m "Add requirements.txt and project README"
git push
