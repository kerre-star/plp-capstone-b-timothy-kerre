"""Builds the stakeholder deliverables from data/pesapap.db (run after notebooks 01-03):
reports/dashboard.png, visual_report.pdf, slides.pdf, stakeholder_summary.xlsx, reports/looker/*.csv
    python src/build_reports.py
"""
import json, re, sqlite3, textwrap
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]; REP = ROOT / "reports"; (REP / "looker").mkdir(exist_ok=True)
conn = sqlite3.connect(ROOT / "data" / "pesapap.db")
parts = re.split(r"^-- ==== (\w+) ====\s*$", (ROOT / "sql" / "queries.sql").read_text(), flags=re.M)
Q = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}
conn.executescript(Q["setup"])
R = {k: pd.read_sql(v, conn) for k, v in Q.items() if k != "setup"}
um = pd.read_sql("SELECT * FROM user_metrics", conn)
tx = pd.read_sql("SELECT t.*, u.county, u.acquisition_channel AS channel FROM transactions t JOIN users u USING(user_id)", conn)
st = json.load(open(REP / "stat_test.json"))
CH = ["Referral", "Agent", "Search", "Social"]
COL = {"Referral": "#1b7f5c", "Agent": "#2f6db5", "Search": "#8a8f98", "Social": "#d9822b"}
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 9})

# ---------- shared numbers ----------
active = um.lifetime_txns > 0
q1 = R["q1"].set_index("channel").loc[CH]; q3 = R["q3"]; q5 = R["q5"]
c4 = R["q4"][R["q4"].cohort_month < "2026-07"]
piv = c4.pivot(index="cohort_month", columns="month_offset", values="retention_pct")
avg_ret = piv.mean()
rfm = R["q6"]; seg = rfm.groupby("segment").agg(users=("user_id", "count"), gmv=("monetary", "sum"), avg_gmv=("monetary", "mean"))
seg["share"] = 100 * seg.gmv / seg.gmv.sum()
kpi = {"Users": f"{len(um):,}", "30-day activation": f"{um.activated_30d.mean():.1%}", "D30 retention": f"{um.retained_d30.mean():.1%}",
       "GMV (KES)": f"{tx.amount.sum()/1e6:,.1f}M", "90-day GMV / signup": f"KES {um.gmv_90d.mean():,.0f}", "60-day churn": f"{((um.last_txn_date <= '2026-08-01') & active).sum()/active.sum():.0%}"}

def cards(fig, y, h=0.1):
    for i, (k, v) in enumerate(kpi.items()):
        ax = fig.add_axes([0.03 + i * 0.158, y, 0.145, h]); ax.axis("off")
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, fc="#f2f5f4", ec="#d0d7d4", transform=ax.transAxes))
        ax.text(.5, .62, v, ha="center", va="center", fontsize=15, weight="bold", color="#14463a", transform=ax.transAxes)
        ax.text(.5, .2, k, ha="center", va="center", fontsize=8, color="#555", transform=ax.transAxes)

def trend(ax):
    m = q5.copy(); x = range(len(m))
    ax.bar(x, m.gmv_kes / 1e6, color="#2f6db5"); ax.set_xticks(list(x), [s[5:] for s in m.txn_month]); ax.set_ylabel("GMV (KES M)")
    ax.set_title("Monthly GMV (signups stop 1 Jul: later decline = cohort ageing)", fontsize=9, loc="left")
    a2 = ax.twinx(); a2.plot(x, m.active_users, color="#d9822b", marker="o"); a2.set_ylabel("Active users", color="#d9822b"); a2.spines["top"].set_visible(False)

def channel_bars(ax):
    w = .38; x = np.arange(4)
    ax.bar(x - w/2, q1.activation_30d_pct, w, label="Activated <30d", color="#2f6db5"); ax.bar(x + w/2, q1.retained_d30_pct, w, label="Retained D30", color="#1b7f5c")
    for i, (a, r) in enumerate(zip(q1.activation_30d_pct, q1.retained_d30_pct)):
        ax.text(i - w/2, a + 1, f"{a:.0f}", ha="center", fontsize=7); ax.text(i + w/2, r + 1, f"{r:.0f}", ha="center", fontsize=7)
    ax.set_xticks(x, CH); ax.set_ylabel("% of signups"); ax.legend(fontsize=7, frameon=False); ax.set_title("Channel quality", fontsize=9, loc="left")

def county_bars(ax):
    d = q3[q3.county != "Unknown"].sort_values("gmv_90d_per_signup_kes")
    ax.barh(d.county, d.gmv_90d_per_signup_kes, color="#1b7f5c"); ax.set_title("90-day GMV per signup (KES) by county", fontsize=9, loc="left")
    for i, v in enumerate(d.gmv_90d_per_signup_kes): ax.text(v + 80, i, f"{v:,.0f}", va="center", fontsize=7)

def cohort_heat(ax):
    im = ax.imshow(piv.values, cmap="Greens", vmin=0, vmax=70)
    ax.set_xticks(range(piv.shape[1]), piv.columns); ax.set_yticks(range(piv.shape[0]), piv.index)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            if not np.isnan(piv.values[i, j]): ax.text(j, i, f"{piv.values[i, j]:.0f}", ha="center", va="center", fontsize=7)
    ax.set_xlabel("months since signup (blank = not yet observable)"); ax.set_title("Cohort retention (% active)", fontsize=9, loc="left")

def rfm_bars(ax):
    s = seg.sort_values("share"); ax.barh(s.index, s.share, color="#8a8f98")
    for i, (v, n) in enumerate(zip(s.share, s.users)): ax.text(v + .5, i, f"{v:.0f}% of GMV · {n:,} users", va="center", fontsize=7)
    ax.set_xlim(0, 75); ax.set_title("RFM segments: share of GMV", fontsize=9, loc="left")

# ---------- dashboard.png ----------
fig = plt.figure(figsize=(16, 9), facecolor="white")
fig.text(.03, .955, "PesaPap Growth Dashboard · Jan–Sep 2026", fontsize=18, weight="bold", color="#14463a")
fig.text(.03, .925, "Static preview of the Looker Studio dashboard · filter controls in the live version: signup month, acquisition channel, county", fontsize=9, color="#666")
cards(fig, .79)
trend(fig.add_axes([.05, .47, .42, .26])); channel_bars(fig.add_axes([.55, .47, .2, .26])); county_bars(fig.add_axes([.83, .47, .14, .26]))
cohort_heat(fig.add_axes([.05, .07, .42, .30])); rfm_bars(fig.add_axes([.60, .07, .37, .30]))
fig.savefig(REP / "dashboard.png", dpi=110); plt.close(fig)

# ---------- visual_report.pdf ----------
with PdfPages(REP / "visual_report.pdf") as pdf:
    f = plt.figure(figsize=(11.7, 8.3)); f.text(.05, .93, "PesaPap visual report · 1/3 Overview", fontsize=16, weight="bold", color="#14463a"); cards(f, .78, .11)
    trend(f.add_axes([.07, .43, .55, .28])); county_bars(f.add_axes([.76, .43, .2, .28]))
    f.text(.05, .30, "Reading guide: GMV and active users climb until June because new signups arrive every month; they fall after 1 July because the dataset\ncontains no new signups, so the decline reflects cohort ageing, not market decline. Nairobi yields the highest 90-day value per signup.", fontsize=9, color="#333")
    pdf.savefig(f); plt.close(f)
    f = plt.figure(figsize=(11.7, 8.3)); f.text(.05, .93, "2/3 Acquisition channels", fontsize=16, weight="bold", color="#14463a")
    channel_bars(f.add_axes([.07, .55, .38, .32]))
    ax = f.add_axes([.58, .55, .38, .32])
    for c in CH:
        s = um[um.channel == c]; ax.bar(c, s.gmv_90d.mean(), color=COL[c])
    ax.set_title("90-day GMV per signup (KES)", fontsize=9, loc="left")
    f.text(.05, .40, f"Chi-square test: retention depends on channel (chi2 = {st['chi2']:.0f}, p < 0.001, Cramér's V = {st['cramers_v']:.2f}).\nReferral retains {st['gap_pp']:.0f} pp more users than Social (95% CI {st['ci_lo']:.0f} to {st['ci_hi']:.0f} pp).", fontsize=10, color="#333")
    pdf.savefig(f); plt.close(f)
    f = plt.figure(figsize=(11.7, 8.3)); f.text(.05, .93, "3/3 Retention and customer value", fontsize=16, weight="bold", color="#14463a")
    cohort_heat(f.add_axes([.07, .50, .42, .34])); rfm_bars(f.add_axes([.62, .50, .34, .34]))
    f.text(.05, .30, f"Average retention falls from {avg_ret[1]:.0f}% in month 1 to {avg_ret[2]:.0f}% in month 2 (the largest single drop) and {avg_ret[4]:.0f}% by month 4.\nChampions are {seg.loc['Champions','users']/len(rfm):.0%} of active users but {seg.loc['Champions','share']:.0f}% of GMV. At Risk users hold {seg.loc['At Risk','share']:.0f}% of GMV.", fontsize=10, color="#333")
    pdf.savefig(f); plt.close(f)

# ---------- slides.pdf (10 slides) ----------
shift = (q1.loc["Referral", "gmv_90d_per_signup_kes"] - q1.loc["Social", "gmv_90d_per_signup_kes"])
atr = seg.loc["At Risk"]
def slide(pdf, title, bullets=None, draw=None, num=0):
    f = plt.figure(figsize=(13.33, 7.5)); f.patch.set_facecolor("white")
    f.add_axes([0, .93, 1, .07]).axis("off"); f.patches.append(plt.Rectangle((0, .9), 1, .1, transform=f.transFigure, fc="#14463a"))
    f.text(.04, .93, title, color="white", fontsize=22, weight="bold", va="center")
    if bullets:
        y = .80
        for b in bullets:
            for k, line in enumerate(textwrap.wrap(b, 62 if draw else 95)):
                f.text(.05 if k == 0 else .075, y, ("•  " if k == 0 else "") + line, fontsize=15, va="top"); y -= .052
            y -= .025
    if draw: draw(f)
    f.text(.96, .02, f"{num}/10", ha="right", fontsize=9, color="#888"); pdf.savefig(f); plt.close(f)

with PdfPages(REP / "slides.pdf") as pdf:
    f = plt.figure(figsize=(13.33, 7.5)); f.patch.set_facecolor("#14463a")
    f.text(.06, .60, "Which PesaPap channels deserve the next shilling?", color="white", fontsize=32, weight="bold")
    f.text(.06, .48, "Acquisition quality, retention and customer value, Jan–Sep 2026", color="#cfe5dc", fontsize=18)
    f.text(.06, .20, "Timothy Kerre · PLP Data Analytics Capstone · Track B (Fintech & Mobile Money)\nSynthetic data, seed 77", color="white", fontsize=13); pdf.savefig(f); plt.close(f)
    slide(pdf, "The problem and the decision", [
        "Stakeholder: Head of Growth, PesaPap (Kenyan digital payments).",
        "Decision: which acquisition channels to fund, and where to focus retention.",
        "Questions: which channels activate and retain best? Is the gap real? Where does churn concentrate? Who is at risk?",
        "Success: a tested channel ranking and a quantified budget-shift recommendation."], num=2)
    slide(pdf, "Data and preparation", [
        "10,000 users and 92,359 clean transactions (Jan–Sep 2026), loaded in SQLite.",
        "Raw data had issues in all six quality dimensions: 14 audit checks, 15 logged cleaning steps.",
        "Removed: 1,408 pre-signup and 187 future-dated transactions, 759 duplicates, 284 orphans, 658 invalid amounts.",
        "Privacy: phone numbers dropped, IDs replaced by salted hashes, outputs aggregated."], num=3)
    def d4(f):
        for i, (k, v) in enumerate(kpi.items()):
            ax = f.add_axes([.06 + (i % 3) * .3, .55 - (i // 3) * .26, .27, .21]); ax.axis("off")
            ax.add_patch(plt.Rectangle((0, 0), 1, 1, fc="#f2f5f4", ec="#d0d7d4", transform=ax.transAxes))
            ax.text(.5, .58, v, ha="center", va="center", fontsize=24, weight="bold", color="#14463a", transform=ax.transAxes)
            ax.text(.5, .18, k, ha="center", fontsize=12, color="#555", transform=ax.transAxes)
    slide(pdf, "KPI scorecard", draw=d4, num=4)
    slide(pdf, "Growth: strong ramp, then cohort ageing", draw=lambda f: (trend(f.add_axes([.07, .30, .85, .50])),
        f.text(.07, .12, "No new signups after 1 July in this dataset, so the GMV decline after June is cohort ageing, not a market decline.", fontsize=14)), num=5)
    slide(pdf, "Channel quality differs sharply", draw=lambda f: (channel_bars(f.add_axes([.07, .22, .5, .58])),
        f.text(.62, .70, f"Referral: {q1.loc['Referral','retained_d30_pct']:.0f}% retained at D30\nSocial: {q1.loc['Social','retained_d30_pct']:.0f}% retained at D30\n\n90-day GMV per signup:\nReferral KES {q1.loc['Referral','gmv_90d_per_signup_kes']:,.0f}\nSocial KES {q1.loc['Social','gmv_90d_per_signup_kes']:,.0f}", fontsize=15, va="top")), num=6)
    slide(pdf, "Is the gap real? Yes", [
        "H0: D30 retention is the same in all four channels. Test: chi-square, alpha 0.05.",
        f"Result: chi2 = {st['chi2']:.0f}, df = 3, p < 0.001. Reject H0. Cramér's V = {st['cramers_v']:.2f}.",
        f"Referral retains {st['gap_pp']:.0f} pp more users than Social (95% CI {st['ci_lo']:.0f} to {st['ci_hi']:.0f} pp).",
        "Association, not proof of cause: channels attract different users."], num=7)
    slide(pdf, "Churn concentrates in months 2 to 4", draw=lambda f: (cohort_heat(f.add_axes([.07, .20, .50, .58])),
        f.text(.62, .70, f"Average retention:\nMonth 1: {avg_ret[1]:.0f}%\nMonth 2: {avg_ret[2]:.0f}% (biggest drop)\nMonth 4: {avg_ret[4]:.0f}%\n\nSocial users: {R['q8'].channel.eq('Social').head(4).shape[0] and R['q8'][R['q8'].channel=='Social'].churned_60d_pct.mean():.0f}% silent 60+ days\nReferral users: {R['q8'][R['q8'].channel=='Referral'].churned_60d_pct.mean():.0f}%", fontsize=15, va="top")), num=8)
    slide(pdf, "Recommendations and impact", [
        f"1. Shift budget from Social to Referral and Agent. Per 1,000 signups moved: about {st['gap_pp']*10:.0f} more retained users and KES {shift*1000/1e6:.1f}M more 90-day GMV (before acquisition costs).",
        f"2. Launch a month-2 win-back journey. At Risk users ({atr.users:,.0f}) hold {atr.share:.0f}% of GMV; recovering 10% is about {atr.users*.1:,.0f} users worth KES {atr.avg_gmv*atr.users*.1/1e6:.1f}M at their historic value.",
        "3. Prioritise Nairobi, highest 90-day value per signup (KES 8,718 vs KES 6,718 in Kisumu)."], num=9)
    slide(pdf, "Limitations and next steps", [
        "Synthetic data: effect sizes are illustrative, not PesaPap's real numbers.",
        "No acquisition cost or fee revenue: recommendations are about value, not profit.",
        "Observational: validate the budget shift with a controlled test before scaling.",
        "Referral supply is limited: returns may fall as volume grows.",
        "Next: add cost data, test a referral incentive, build the retention journey."], num=10)

# ---------- Looker extracts (aggregated, no identifiers) ----------
um["signup_month"] = um.signup_date.str[:7] + "-01"
lk = um.groupby(["signup_month", "channel", "county"]).agg(signups=("user_id", "count"), activated_30d=("activated_30d", "sum"),
        retained_d30=("retained_d30", "sum"), gmv_90d_kes=("gmv_90d", "sum")).reset_index()
lk = lk[(lk.signup_month < "2026-07-01")]; lk.to_csv(REP / "looker" / "looker_signup_cohorts.csv", index=False)
tx["txn_month"] = tx.txn_date.str[:7] + "-01"
la = tx.groupby(["txn_month", "channel", "county", "product"]).agg(txns=("txn_id", "count"), gmv_kes=("amount", "sum")).reset_index()
la.to_csv(REP / "looker" / "looker_monthly_activity.csv", index=False)

# ---------- stakeholder_summary.xlsx ----------
MIN_N = 20
chan = um.groupby("channel").agg(Signups=("user_id", "count"), Activation_30d=("activated_30d", "mean"), Retention_D30=("retained_d30", "mean"),
        GMV_90d_per_signup_KES=("gmv_90d", "mean"), Total_GMV_KES=("lifetime_gmv", "sum")).reindex(CH).reset_index().rename(columns={"channel": "Channel"})
ch_ch = R["q8"].groupby("channel").churned_60d_pct.mean().reindex(CH).values / 100
chan["Churned_60d_among_active"] = ch_ch
cty = um.groupby("county").agg(Signups=("user_id", "count"), Activation_30d=("activated_30d", "mean"), Retention_D30=("retained_d30", "mean"),
        GMV_90d_per_signup_KES=("gmv_90d", "mean"), Total_GMV_KES=("lifetime_gmv", "sum")).reset_index().rename(columns={"county": "County"}).sort_values("GMV_90d_per_signup_KES", ascending=False)
detail = um.groupby(["channel", "county", "age_band"]).agg(Signups=("user_id", "count"), Activation_30d=("activated_30d", "mean"),
        Retention_D30=("retained_d30", "mean"), GMV_90d_per_signup_KES=("gmv_90d", "mean")).reset_index()
detail = detail[detail.Signups >= MIN_N].rename(columns={"channel": "Channel", "county": "County", "age_band": "Age band"})
monthly = q5.rename(columns={"txn_month": "Month", "txns": "Transactions", "active_users": "Active users", "gmv_kes": "GMV (KES)", "gmv_mom_growth_pct": "GMV MoM growth %"})
cohort = piv.reset_index().rename(columns={"cohort_month": "Signup cohort"}); cohort.columns = [f"Month {c}" if isinstance(c, (int, np.integer)) else c for c in cohort.columns]
cohort.insert(1, "Cohort size", c4.groupby("cohort_month").cohort_size.first().values)
rf = seg.reset_index().rename(columns={"segment": "RFM segment", "users": "Users", "gmv": "GMV (KES)", "avg_gmv": "Avg GMV per user (KES)", "share": "Share of GMV %"}).round(1)
readme = pd.DataFrame({"Item": ["Source", "Period", "Privacy", "Activation_30d", "Retention_D30", "GMV_90d_per_signup", "Churned_60d", "Small groups", "Filtering"],
    "Description": ["PesaPap synthetic dataset (seed 77), cleaned; see repository", "Signups Jan 1 to Jul 1 2026; transactions to 30 Sep 2026",
    "Aggregated only; no names, phone numbers or user IDs", "Share of signups with a transaction within 30 days of signup", "Share of signups with a transaction on days 30-59 after signup",
    "Average GMV in the first 90 days after signup (KES)", "Ever-active users silent since 1 Aug 2026 or earlier", f"Segments with fewer than {MIN_N} signups are suppressed",
    "Use the filter arrows on any header row (channel, county, age band...)"]})

pct_cols = {"Activation_30d", "Retention_D30", "Churned_60d_among_active"}
with pd.ExcelWriter(REP / "stakeholder_summary.xlsx", engine="openpyxl") as xw:
    for name, df in [("Read me", readme), ("Channel summary", chan), ("County summary", cty), ("Segment detail", detail),
                     ("Monthly trend", monthly), ("Cohort retention", cohort), ("RFM segments", rf)]:
        df.to_excel(xw, sheet_name=name, index=False); ws = xw.sheets[name]
        for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="14463A"); c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        for j, col in enumerate(df.columns, 1):
            ws.column_dimensions[get_column_letter(j)].width = max(14, min(60, int(df[col].astype(str).str.len().max()) + 3, 60)) if name == "Read me" else max(14, len(str(col)) + 3)
            for r in range(2, len(df) + 2):
                cell = ws.cell(r, j)
                if col in pct_cols: cell.number_format = "0.0%"
                elif "KES" in str(col) or col in ("Signups", "Transactions", "Active users", "Users", "Cohort size"): cell.number_format = "#,##0"
        ws.column_dimensions["A"].width = 24 if name == "Read me" else ws.column_dimensions["A"].width
    xw.sheets["Read me"].column_dimensions["B"].width = 90
print("reports built")
