"""PesaPap extended synthetic dataset generator (Track B: Fintech & Mobile Money).

Run:  python data/generate_data.py          (seed 77, 10,000 users, ~80-90k transactions)
Writes RAW files with deliberate data-quality problems to data/raw/:
    users_raw.csv, transactions_raw.csv
The raw users file contains a synthetic phone number (personal identifier). It is
removed/pseudonymised by src/cleaning.py, and data/raw/ is git-ignored.
"""
from pathlib import Path
import numpy as np, pandas as pd

SEED, N_USERS = 77, 10_000
CUTOFF = pd.Timestamp("2026-09-30")          # last day of activity in the dataset
OUT = Path(__file__).resolve().parent / "raw"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(SEED)

CHANNELS = ["Referral", "Agent", "Search", "Social"]
ACT_P    = {"Referral": .90, "Agent": .82, "Search": .76, "Social": .64}   # P(makes a first transaction)
CHURN    = {"Referral": .10, "Agent": .17, "Search": .21, "Social": .33}   # monthly churn once active
COUNTIES = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret"]
COUNTY_P = [.34, .18, .16, .17, .15]
COUNTY_ACT = {"Nairobi": 1.15, "Mombasa": 1.0, "Kisumu": .90, "Nakuru": 1.0, "Eldoret": .95}
AGES = ["18-24", "25-34", "35-44", "45+"]
PRODUCTS = ["Airtime", "Bill Pay", "Send Money", "Merchant Pay"]
PROD_MU  = {"Airtime": 5.6, "Bill Pay": 7.3, "Send Money": 6.9, "Merchant Pay": 7.0}

# ---------------- users ----------------
day_w = 1 + np.arange(182) / 181                      # signups grow over Jan-Jun 2026
signup = pd.Timestamp("2026-01-01") + pd.to_timedelta(rng.choice(182, N_USERS, p=day_w / day_w.sum()), unit="D")
users = pd.DataFrame({
    "user_id": np.arange(1, N_USERS + 1),
    "phone_number": ["+2547" + str(x).zfill(8) for x in rng.choice(10**8, N_USERS, replace=False)],
    "signup_date": signup,
    "county": rng.choice(COUNTIES, N_USERS, p=COUNTY_P),
    "acquisition_channel": rng.choice(CHANNELS, N_USERS, p=[.20, .25, .30, .25]),
    "age_band": rng.choice(AGES, N_USERS, p=[.30, .36, .21, .13]),
})

# ---------------- behaviour -> transactions ----------------
ch = users.acquisition_channel
activated = rng.random(N_USERS) < ch.map(ACT_P).values
life_months = rng.geometric(ch.map(CHURN).values)                 # months the user stays active
window = 30 * life_months
rate_pm = rng.gamma(2.0, 1.6, N_USERS) * users.county.map(COUNTY_ACT).values   # txns per active month
delay = np.minimum(rng.exponential(5, N_USERS), 40)
n_txn = np.where(activated, np.maximum(1, rng.poisson(rate_pm / 30 * window)), 0)

uid = np.repeat(users.user_id.values, n_txn)
idx = np.repeat(np.arange(N_USERS), n_txn)
first = np.r_[True, uid[1:] != uid[:-1]]
offset = np.where(first, 0, np.floor(rng.random(len(uid)) * window[idx]))
tdate = users.signup_date.values[idx] + pd.to_timedelta(delay[idx] + offset, unit="D").values
tx = pd.DataFrame({"user_id": uid, "txn_date": pd.to_datetime(tdate).floor("D")})
tx = tx[tx.txn_date <= CUTOFF].sort_values("txn_date", kind="stable").reset_index(drop=True)
tx.insert(0, "txn_id", np.arange(1, len(tx) + 1))
tx["product"] = rng.choice(PRODUCTS, len(tx), p=[.30, .20, .35, .15])
tx["amount"] = np.maximum(10, rng.lognormal(tx["product"].map(PROD_MU).values, 0.8).round(0))

# ---------------- inject realistic data-quality problems ----------------
def pick(n_rows, frac): return rng.choice(n_rows, int(n_rows * frac), replace=False)

u = users.copy()
u["signup_date"] = u.signup_date.dt.strftime("%Y-%m-%d")
i = pick(len(u), .015); u.loc[i, "signup_date"] = users.signup_date.iloc[i].dt.strftime("%d/%m/%Y")   # mixed format
u.loc[pick(len(u), .03), "county"] = np.nan                                                          # missing
i = pick(len(u), .04); u.loc[i, "county"] = u.loc[i, "county"].str.lower() + " "                       # case/space variants
u["county"] = u.county.where(u.county.notna() & (u.county.str.strip() != "nan"), np.nan)
i = pick(len(u), .02); u.loc[i, "acquisition_channel"] = u.loc[i, "acquisition_channel"].str.upper()
u.loc[pick(len(u), .05), "age_band"] = np.nan
u = pd.concat([u, u.sample(int(.01 * len(u)), random_state=1)], ignore_index=True)                    # duplicate rows

t = tx.copy()
t.loc[pick(len(t), .02), "product"] = np.nan
i = pick(len(t), .005); t.loc[i, "amount"] = rng.choice([0, -150, -500], len(i))                      # zero/negative
i = pick(len(t), .002); t.loc[i, "amount"] = rng.integers(300_000, 1_000_000, len(i))                 # extreme outliers
i = pick(len(t), .015)                                                                                # before signup
sd = users.set_index("user_id").signup_date.reindex(t.loc[i, "user_id"]).values
t.loc[i, "txn_date"] = sd - pd.to_timedelta(rng.integers(1, 30, len(i)), unit="D")
i = pick(len(t), .003); t.loc[i, "user_id"] = rng.integers(N_USERS + 1, N_USERS + 60, len(i))        # orphan users
i = pick(len(t), .002); t.loc[i, "txn_date"] = CUTOFF + pd.to_timedelta(rng.integers(1, 60, len(i)), unit="D")  # future
t["txn_date"] = pd.to_datetime(t.txn_date).dt.strftime("%Y-%m-%d")
t = pd.concat([t, t.sample(int(.008 * len(t)), random_state=2)], ignore_index=True)                  # duplicate rows

u.to_csv(OUT / "users_raw.csv", index=False)
t.to_csv(OUT / "transactions_raw.csv", index=False)
print(f"users_raw: {len(u):,} rows | transactions_raw: {len(t):,} rows -> {OUT}")
