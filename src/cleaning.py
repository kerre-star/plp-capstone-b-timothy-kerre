"""Reusable data-quality audit and cleaning pipeline for the PesaPap capstone.

    audit_quality(users_raw, txns_raw)  -> DataFrame (six-dimension audit of the RAW data)
    clean_data(users_raw, txns_raw)     -> (users_clean, txns_clean, cleaning_log)

Privacy: the raw phone number is dropped and user_id is replaced by a salted SHA-256
pseudonym (user_key, first 12 hex chars). Set PESAPAP_SALT in production; the default is a
demo salt for reproducibility.
"""
import hashlib, os
import pandas as pd

CUTOFF = "2026-09-30"
SIGNUP_START = "2026-01-01"
MAX_TXN_AMOUNT = 250_000          # assumed single-transaction platform limit (KES)
COUNTIES = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret"]
CHANNELS = ["Referral", "Agent", "Search", "Social"]
AGE_BANDS = ["18-24", "25-34", "35-44", "45+"]
SALT = os.environ.get("PESAPAP_SALT", "pesapap-capstone-demo-salt")


def pseudonymise(values, salt=SALT):
    """Salted SHA-256 pseudonym (12 hex chars) for each value."""
    return values.map(lambda v: hashlib.sha256(f"{salt}:{v}".encode()).hexdigest()[:12])


def _parse_signup(s):
    """Parse ISO dates first, then dd/mm/YYYY. Returns (parsed, n_alt_format)."""
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    alt = pd.to_datetime(s.where(iso.isna()), format="%d/%m/%Y", errors="coerce")
    return iso.fillna(alt), int((iso.isna() & alt.notna()).sum())


def audit_quality(users, txns, cutoff=CUTOFF):
    """Six-dimension audit of the raw tables: one row per check."""
    rows = []
    def add(dim, table, check, n, total):
        rows.append({"dimension": dim, "table": table, "check": check,
                     "failing_rows": int(n), "pct": round(100 * n / total, 2)})
    nu, nt = len(users), len(txns)
    signup, n_alt = _parse_signup(users.signup_date)
    tdate = pd.to_datetime(txns.txn_date, errors="coerce")
    sd = signup.groupby(users.user_id).first()
    before = tdate < txns.user_id.map(sd)

    add("Completeness", "users", "county missing", users.county.isna().sum(), nu)
    add("Completeness", "users", "age_band missing", users.age_band.isna().sum(), nu)
    add("Completeness", "transactions", "product missing", txns["product"].isna().sum(), nt)
    add("Validity", "users", "signup_date not in YYYY-MM-DD", n_alt, nu)
    add("Validity", "users", "signup_date unparseable", signup.isna().sum(), nu)
    add("Validity", "transactions", "amount <= 0", (txns.amount <= 0).sum(), nt)
    add("Validity", "transactions", f"amount > {MAX_TXN_AMOUNT:,} (above platform limit)", (txns.amount > MAX_TXN_AMOUNT).sum(), nt)
    add("Accuracy", "transactions", "txn_date before the user's signup_date", before.sum(), nt)
    add("Consistency", "users", "county label not in canonical form (case/spaces)",
        (users.county.notna() & ~users.county.isin(COUNTIES)).sum(), nu)
    add("Consistency", "users", "channel label not in canonical form (case)",
        (~users.acquisition_channel.isin(CHANNELS)).sum(), nu)
    add("Consistency", "transactions", "user_id not found in users (orphan)", (~txns.user_id.isin(users.user_id)).sum(), nt)
    add("Uniqueness", "users", "duplicate user_id rows", users.duplicated("user_id").sum(), nu)
    add("Uniqueness", "transactions", "duplicate txn_id rows", txns.duplicated("txn_id").sum(), nt)
    add("Timeliness", "transactions", f"txn_date after cutoff {cutoff} (future-dated)", (tdate > pd.Timestamp(cutoff)).sum(), nt)
    return pd.DataFrame(rows)


def clean_data(users_raw, txns_raw, cutoff=CUTOFF, salt=SALT):
    """Clean both tables. Returns (users_clean, txns_clean, cleaning_log)."""
    log = []
    def add(table, dim, issue, n, action, why, before, after):
        log.append({"table": table, "dimension": dim, "issue": issue, "rows_affected": int(n),
                    "action": action, "justification": why, "rows_before": int(before), "rows_after": int(after)})

    u, t = users_raw.copy(), txns_raw.copy()

    # ---------- users ----------
    n0 = len(u)
    u = u.drop_duplicates("user_id", keep="first")
    add("users", "Uniqueness", "duplicate user_id rows", n0 - len(u), "dropped, kept first",
        "user_id is the primary key; exact duplicates would double-count users", n0, len(u))

    u["signup_date"], n_alt = _parse_signup(u.signup_date)
    add("users", "Validity", "signup_date in dd/mm/YYYY format", n_alt, "parsed with explicit format",
        "values are valid dates in a second format; nothing is lost by converting", len(u), len(u))
    n0 = len(u)
    u = u[u.signup_date.between(SIGNUP_START, cutoff)]
    add("users", "Validity", "signup_date unparseable or outside the study window", n0 - len(u), "dropped",
        "cannot place the user in a cohort", n0, len(u))

    raw_c = u.county.copy()
    u["county"] = u.county.str.strip().str.title()
    fixed = (raw_c.notna() & (raw_c != u.county)).sum()
    add("users", "Consistency", "county case/whitespace variants", fixed, "stripped and title-cased",
        "same county spelled differently would split groups", len(u), len(u))
    miss = u.county.isna().sum()
    u["county"] = u.county.where(u.county.isin(COUNTIES), "Unknown").fillna("Unknown")
    add("users", "Completeness", "county missing", miss, "set to 'Unknown'",
        "keeps the user in all non-county analysis; flagged rather than guessed", len(u), len(u))

    raw_ch = u.acquisition_channel.copy()
    u["acquisition_channel"] = u.acquisition_channel.str.strip().str.title()
    add("users", "Consistency", "channel label case variants", (raw_ch != u.acquisition_channel).sum(),
        "title-cased", "'SOCIAL' and 'Social' are the same channel", len(u), len(u))
    miss = u.age_band.isna().sum()
    u["age_band"] = u.age_band.fillna("Unknown")
    add("users", "Completeness", "age_band missing", miss, "set to 'Unknown'",
        "age is optional; imputing would invent demographics", len(u), len(u))

    # ---------- transactions ----------
    n0 = len(t)
    t = t.drop_duplicates("txn_id", keep="first")
    add("transactions", "Uniqueness", "duplicate txn_id rows", n0 - len(t), "dropped, kept first",
        "double-counted transactions inflate GMV", n0, len(t))

    n0 = len(t)
    t = t[t.user_id.isin(u.user_id)]
    add("transactions", "Consistency", "user_id not in users (orphan)", n0 - len(t), "dropped",
        "broken foreign key: no signup date, channel or county to attribute", n0, len(t))

    n0 = len(t)
    bad = t.amount.isna() | (t.amount <= 0)
    t = t[~bad]
    add("transactions", "Validity", "amount missing, zero or negative", n0 - len(t), "dropped",
        "not a real payment value", n0, len(t))
    n0 = len(t)
    t = t[t.amount <= MAX_TXN_AMOUNT]
    add("transactions", "Validity", f"amount above KES {MAX_TXN_AMOUNT:,} platform limit", n0 - len(t), "dropped",
        "implausible (values reach KES 1M vs a median near KES 1k); would distort means and GMV", n0, len(t))

    miss = t["product"].isna().sum()
    t["product"] = t["product"].fillna("Unknown")
    add("transactions", "Completeness", "product missing", miss, "set to 'Unknown'",
        "amount and date are valid, so keep for GMV; excluded from product mix interpretation", len(t), len(t))

    t["txn_date"] = pd.to_datetime(t.txn_date, errors="coerce")
    n0 = len(t)
    t = t[t.txn_date <= cutoff]
    add("transactions", "Timeliness", f"txn_date after cutoff {cutoff}", n0 - len(t), "dropped",
        "future-dated transactions cannot have happened", n0, len(t))
    n0 = len(t)
    t = t[t.txn_date >= t.user_id.map(u.set_index("user_id").signup_date)]
    add("transactions", "Accuracy", "txn_date before the user's signup_date", n0 - len(t), "dropped",
        "impossible sequence; cannot tell which date is wrong, so exclude (conservative)", n0, len(t))

    # ---------- privacy: pseudonymise ids, drop phone ----------
    u["user_key"] = pseudonymise(u.user_id, salt)
    t["user_key"] = t.user_id.map(dict(zip(u.user_id, u.user_key)))
    add("users", "Privacy", "phone_number (direct identifier) and raw user_id", len(u),
        "phone dropped; user_id replaced by salted SHA-256 user_key",
        "outputs must not identify individuals (Kenya Data Protection Act 2019)", len(u), len(u))
    u = u.rename(columns={"user_key": "uk"}).drop(columns=["user_id", "phone_number"]).rename(columns={"uk": "user_id"})
    t = t.drop(columns=["user_id", "user_key"]).assign(user_id=t.user_key.values)

    users_clean = u[["user_id", "signup_date", "county", "acquisition_channel", "age_band"]].reset_index(drop=True)
    txns_clean = t[["txn_id", "user_id", "txn_date", "product", "amount"]].reset_index(drop=True)
    users_clean["signup_date"] = users_clean.signup_date.dt.strftime("%Y-%m-%d")
    txns_clean["txn_date"] = txns_clean.txn_date.dt.strftime("%Y-%m-%d")
    cl = pd.DataFrame(log)
    cl["pct_of_table"] = (100 * cl.rows_affected / cl.rows_before).round(2)
    return users_clean, txns_clean, cl
