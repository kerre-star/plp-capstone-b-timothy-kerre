# PesaPap Growth Analytics: Capstone (Track B, Fintech & Mobile Money)

## Business problem
PesaPap, a Kenyan digital-payments start-up, spends on four acquisition channels (Referral, Agent, Search, Social) but has never compared the *quality* of the users each one brings. The Head of Growth must decide **which channels to fund and where to focus retention**.
Questions: (1) which channels activate and retain best, and is the gap statistically real? (2) which county × channel segments create value? (3) where is churn concentrated? (4) which users are at risk? **Success:** a tested channel ranking and a quantified budget-shift recommendation.

## Key findings
- **Referral users retain 29 pp better than Social** (D30 retention 68.5% vs 39.7%; chi-square p < 0.001, 95% CI 26.0–31.6 pp) and are worth ~1.9× more in the first 90 days (KES 10,231 vs 5,422).
- **Churn peaks in month 2:** cohort retention falls from 62% (month 1) to 50% (month 2) and 34% (month 4).
- **Champions = 21% of active users but 48% of GMV;** the 1,017 At Risk users hold 12% of GMV.
- **Recommendation:** shift budget from Social to Referral/Agent (~288 more retained users and KES 4.8M more 90-day GMV per 1,000 signups moved), launch a month-2 win-back, and validate with a controlled test.
- **Data quality:** all six quality dimensions had issues; 3.4% of raw transactions were removed (see `reports/cleaning_log.csv`).
Full detail: `reports/executive_summary.md`.

## Tools
Python (pandas, NumPy, SciPy, Matplotlib), SQLite + SQL (CTEs, window functions), Jupyter, openpyxl, Looker Studio.

## Dashboard
- Live dashboard (Looker Studio): [https://datastudio.google.com/reporting/827bc7c9-6855-4b1c-84ae-dcac853ba7df]
- Static preview: `reports/dashboard.png` and `reports/visual_report.pdf`

## Repository structure
```
README.md
requirements.txt
data/
  README.md                data source, licence, ethics & privacy statement
  generate_data.py         synthetic data generator (seed 77)
src/
  cleaning.py              audit_quality() and clean_data() -> clean tables + cleaning log
  build_reports.py         builds dashboard, PDFs, Excel and Looker extracts
sql/queries.sql            setup view + 8 commented queries (JOIN, GROUP BY/HAVING, window functions)
notebooks/
  01_cleaning.ipynb        six-dimension audit, cleaning log, load SQLite
  02_eda.ipynb             univariate, bivariate, segmentation
  03_analysis.ipynb        SQL results, KPI scorecard, chi-square test
reports/
  executive_summary.md  visual_report.pdf  dashboard.png  slides.pdf (10 slides)
  stakeholder_summary.xlsx  looker/  looker_studio_guide.md  figures/
```

## How to run
```bash
git clone https://github.com/kerre-star/plp-capstone-b-timothy-kerre.git
cd plp-capstone-b-timothy-kerre
pip install -r requirements.txt
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 01_cleaning.ipynb 02_eda.ipynb 03_analysis.ipynb   # or open and Run All, in order
cd .. && python src/build_reports.py        # optional: rebuilds PDFs, Excel, dashboard image
```
Notebook 01 generates the raw data automatically (seed 77), so every number is reproducible.

## Author
Timothy Kerre · PLP Data Analytics Programme · GitHub: kerre-star
