# Building the live Looker Studio dashboard (≈20 minutes)
The static preview is `reports/dashboard.png`. To create the live version (Lab 4.7):
1. Go to https://lookerstudio.google.com → **Create → Report → File Upload**; upload `reports/looker/looker_signup_cohorts.csv`, then add a second data source `reports/looker/looker_monthly_activity.csv`.
2. Set field types: `signup_month` and `txn_month` → Date (YYYY-MM-DD), `county` → Geo > Region/Country subdivision (or keep as text).
3. **Scorecards** (source: signup cohorts): Signups = SUM(signups); Activation = SUM(activated_30d)/SUM(signups); D30 retention = SUM(retained_d30)/SUM(signups); 90-day GMV per signup = SUM(gmv_90d_kes)/SUM(signups). From the activity source: GMV = SUM(gmv_kes).
4. **Trend:** time series, dimension `txn_month`, metric GMV (activity source).
5. **Breakdowns:** bar chart by `channel` (retention and activation); bar or geo chart by `county` (90-day GMV per signup); stacked bar of GMV by `product`.
6. **Filter controls:** drop-down lists for `channel` and `county`, and a date range on `signup_month`.
7. Design: one colour per channel, titles stating the takeaway, KPI cards on top, trend below, breakdowns beneath.
8. **Share → Manage access → Anyone with the link can view**, then paste the link into README.md under "Dashboard".
