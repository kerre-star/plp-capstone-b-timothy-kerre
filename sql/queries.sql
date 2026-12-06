-- PesaPap capstone (Track B), SQLite. Sections are split by "-- ==== id ====" markers; the
-- notebooks run each one through pd.read_sql. Dataset cutoff (last activity day): 2026-09-30.
-- Definitions: activated = first txn within 30 days of signup; retained_d30 = >=1 txn on days
-- 30-59 after signup (all signups); gmv_90d = GMV in the first 90 days after signup (fair across cohorts).

-- ==== setup ====
-- Business question: how do we get one row per user with the funnel and value measures we need?
DROP VIEW IF EXISTS user_metrics;
CREATE VIEW user_metrics AS
SELECT u.user_id, u.signup_date, u.county, u.acquisition_channel AS channel, u.age_band,
       COUNT(t.txn_id)                                            AS lifetime_txns,
       COALESCE(SUM(t.amount), 0)                                 AS lifetime_gmv,
       MAX(t.txn_date)                                            AS last_txn_date,
       MAX(CASE WHEN JULIANDAY(t.txn_date) - JULIANDAY(u.signup_date) < 30 THEN 1 ELSE 0 END) AS activated_30d,
       MAX(CASE WHEN JULIANDAY(t.txn_date) - JULIANDAY(u.signup_date) >= 30
                 AND JULIANDAY(t.txn_date) - JULIANDAY(u.signup_date) < 60 THEN 1 ELSE 0 END) AS retained_d30,
       COALESCE(SUM(CASE WHEN JULIANDAY(t.txn_date) - JULIANDAY(u.signup_date) < 90 THEN t.amount END), 0) AS gmv_90d
FROM users AS u
LEFT JOIN transactions AS t ON t.user_id = u.user_id
GROUP BY u.user_id;

-- ==== q1 ====
-- Business question (Q1): which acquisition channels bring users who activate and stay?
SELECT m.channel,
       COUNT(*)                                        AS signups,
       ROUND(100.0 * AVG(m.activated_30d), 1)          AS activation_30d_pct,
       ROUND(100.0 * AVG(m.retained_d30), 1)           AS retained_d30_pct,
       ROUND(100.0 * SUM(m.retained_d30) / NULLIF(SUM(m.activated_30d), 0), 1) AS retained_of_activated_pct,
       ROUND(AVG(m.gmv_90d), 0)                        AS gmv_90d_per_signup_kes
FROM user_metrics AS m
GROUP BY m.channel
ORDER BY retained_d30_pct DESC;

-- ==== q2 ====
-- Business question (Q2): which county x channel combinations generate real volume?
-- (JOIN transactions to users; GROUP BY with HAVING to drop thin segments.)
SELECT u.county, u.acquisition_channel AS channel,
       COUNT(DISTINCT t.user_id)         AS transacting_users,
       COUNT(*)                          AS txns,
       SUM(t.amount)                     AS gmv_kes,
       ROUND(AVG(t.amount), 0)           AS avg_ticket_kes
FROM transactions AS t
JOIN users AS u ON u.user_id = t.user_id
WHERE u.county <> 'Unknown'
GROUP BY u.county, u.acquisition_channel
HAVING COUNT(DISTINCT t.user_id) >= 100
ORDER BY gmv_kes DESC
LIMIT 12;

-- ==== q3 ====
-- Business question (Q3): which counties produce the most 90-day value per signup?
SELECT m.county, COUNT(*) AS signups,
       ROUND(100.0 * AVG(m.activated_30d), 1) AS activation_30d_pct,
       ROUND(AVG(m.gmv_90d), 0)               AS gmv_90d_per_signup_kes
FROM user_metrics AS m
GROUP BY m.county
HAVING COUNT(*) >= 200
ORDER BY gmv_90d_per_signup_kes DESC;

-- ==== q4 ====
-- Business question (Q4, churn): what share of each signup-month cohort is active in month 0, 1, 2 ...
-- and how much retention is lost from one month to the next? (CTE + window function LAG)
WITH cohort AS (
    SELECT user_id, SUBSTR(signup_date, 1, 7) AS cohort_month FROM users
),
size AS (
    SELECT cohort_month, COUNT(*) AS cohort_size FROM cohort GROUP BY cohort_month
),
activity AS (
    SELECT c.cohort_month, SUBSTR(t.txn_date, 1, 7) AS activity_month,
           (CAST(SUBSTR(t.txn_date, 1, 4) AS INTEGER) * 12 + CAST(SUBSTR(t.txn_date, 6, 2) AS INTEGER))
         - (CAST(SUBSTR(c.cohort_month, 1, 4) AS INTEGER) * 12 + CAST(SUBSTR(c.cohort_month, 6, 2) AS INTEGER)) AS month_offset,
           COUNT(DISTINCT t.user_id) AS active_users
    FROM transactions AS t
    JOIN cohort AS c ON c.user_id = t.user_id
    GROUP BY c.cohort_month, activity_month
)
SELECT a.cohort_month, a.month_offset, s.cohort_size, a.active_users,
       ROUND(100.0 * a.active_users / s.cohort_size, 1) AS retention_pct,
       ROUND(100.0 * a.active_users / s.cohort_size
             - LAG(100.0 * a.active_users / s.cohort_size) OVER (PARTITION BY a.cohort_month ORDER BY a.month_offset), 1)
             AS change_vs_prev_month_pts
FROM activity AS a
JOIN size AS s ON s.cohort_month = a.cohort_month
ORDER BY a.cohort_month, a.month_offset;

-- ==== q5 ====
-- Business question (Q5): how fast is monthly GMV growing? (window function LAG)
WITH monthly AS (
    SELECT SUBSTR(txn_date, 1, 7) AS txn_month, COUNT(*) AS txns,
           COUNT(DISTINCT user_id) AS active_users, SUM(amount) AS gmv_kes
    FROM transactions
    GROUP BY txn_month
)
SELECT txn_month, txns, active_users, gmv_kes,
       ROUND(100.0 * (gmv_kes - LAG(gmv_kes) OVER (ORDER BY txn_month))
             / LAG(gmv_kes) OVER (ORDER BY txn_month), 1) AS gmv_mom_growth_pct
FROM monthly
ORDER BY txn_month;

-- ==== q6 ====
-- Business question (Q6): which active users are champions, loyal, new, at risk or hibernating (RFM)?
-- As-of date 2026-09-30; scores 1-3 (3 = best); only users with at least one transaction.
WITH rfm_raw AS (
    SELECT user_id,
           CAST(JULIANDAY('2026-09-30') - JULIANDAY(MAX(txn_date)) AS INTEGER) AS recency_days,
           COUNT(*) AS frequency, SUM(amount) AS monetary
    FROM transactions
    GROUP BY user_id
),
scored AS (
    SELECT *, NTILE(3) OVER (ORDER BY recency_days DESC) AS r_score,
              NTILE(3) OVER (ORDER BY frequency ASC)     AS f_score,
              NTILE(3) OVER (ORDER BY monetary ASC)      AS m_score
    FROM rfm_raw
)
SELECT user_id, recency_days, frequency, monetary, r_score, f_score, m_score,
       CASE WHEN r_score = 3 AND f_score = 3 THEN 'Champions'
            WHEN r_score >= 2 AND f_score >= 2 THEN 'Loyal'
            WHEN r_score = 3 AND f_score = 1   THEN 'New / Promising'
            WHEN r_score = 1 AND f_score >= 2  THEN 'At Risk'
            ELSE 'Hibernating' END AS segment
FROM scored;

-- ==== q7 ====
-- Business question (Q7): does product mix differ by channel? (window SUM for share within channel)
SELECT u.acquisition_channel AS channel, t.product, SUM(t.amount) AS gmv_kes,
       ROUND(100.0 * SUM(t.amount) / SUM(SUM(t.amount)) OVER (PARTITION BY u.acquisition_channel), 1) AS pct_of_channel_gmv
FROM transactions AS t
JOIN users AS u ON u.user_id = t.user_id
GROUP BY u.acquisition_channel, t.product
ORDER BY channel, gmv_kes DESC;

-- ==== q8 ====
-- Business question (Q8, churn): among users who ever transacted, what share has been silent for
-- 60+ days (last txn on or before 2026-08-01), by channel and age band?
SELECT m.channel, m.age_band, COUNT(*) AS ever_active_users,
       ROUND(100.0 * AVG(CASE WHEN m.last_txn_date <= '2026-08-01' THEN 1.0 ELSE 0 END), 1) AS churned_60d_pct
FROM user_metrics AS m
WHERE m.lifetime_txns > 0 AND m.age_band <> 'Unknown'
GROUP BY m.channel, m.age_band
HAVING COUNT(*) >= 100
ORDER BY churned_60d_pct DESC;
