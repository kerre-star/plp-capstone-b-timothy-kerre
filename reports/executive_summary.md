# Executive Summary: Where should PesaPap spend its next acquisition shilling?
**For:** Head of Growth · **From:** Timothy Kerre, Data Analyst · **Data:** 10,000 users, 92,359 clean transactions, Jan–Sep 2026 (synthetic)

## The Big Idea
Not all signups are equal. **Referral users retain 29 percentage points better than Social users** and generate almost twice the value in their first 90 days (KES 10,231 vs KES 5,422). Shifting acquisition budget toward Referral and Agent, and fixing the month-2 drop-off, is the biggest growth lever in the data.

## Key findings
1. **Channel quality differs sharply.** 30-day activation: Referral 89%, Agent 82%, Search 76%, Social 64%. Retained at days 30–59: 69%, 58%, 53%, 40%.
2. **The gap is statistically real.** Chi-square test of D30 retention by channel: χ² = 396, df = 3, p < 0.001, Cramér's V = 0.20. Referral − Social = 28.8 pp (95% CI 26.0 to 31.6 pp).
3. **Churn concentrates early.** Average cohort retention is 62% in month 1, falls to 50% in month 2 (the largest single drop, −11.8 pts) and 34% by month 4. Overall, 52% of ever-active users have been silent for 60+ days (Social 67–72%, Referral 31–37%).
4. **Value is concentrated.** Champions are 21% of active users but 48% of GMV. **At Risk users (1,017) hold 12% of GMV** (average KES 13,520 each) and have not transacted for about 154 days.
5. **Geography matters less than channel.** Nairobi yields the highest 90-day value per signup (KES 8,718 vs KES 6,718 in Kisumu), and Referral wins in every county. Age band shows almost no difference.
6. **Headline KPIs.** Activation 77.2%, D30 retention 54.0%, GMV KES 112.9M, average ticket KES 1,222 (median 784), 11.9 transactions per active user.

## Recommendations
1. **Rebalance acquisition spend toward Referral and Agent; cap Social.** Per 1,000 signups moved from Social to Referral: about **288 more retained users and KES 4.8M more 90-day GMV** (before acquisition cost). Start with a 20% budget shift and measure.
2. **Launch a month-2 win-back journey** (reminders, a small incentive on the second transaction) aimed at users going quiet. Recovering **10% of the At Risk segment is about 102 users, roughly KES 1.4M** at their historic value.
3. **Prioritise Nairobi** for premium acquisition and scale-up tests, and treat county as secondary to channel.
4. **Run a controlled test** of the referral incentive before scaling, and track cost per retained user.

## Business impact
If 400 of the roughly 410 Social signups per month are replaced by Referral-quality users, each monthly cohort is worth about **KES 1.9M more in 90-day GMV** and 115 more retained users. Combined with the win-back, the plan is worth several million shillings of GMV a quarter, subject to the limits below.

## Limitations
- **Synthetic data:** effect sizes are illustrative, not PesaPap's real performance.
- **No cost or revenue data:** impact is measured in GMV, not profit; Referral may be capacity-limited and costlier per user.
- **Association, not causation:** channels attract different people, so a budget shift needs a controlled test.
- **Window effects:** signups stop on 1 July, so later GMV decline is cohort ageing; the July cohort (1 day) is excluded; 1–8 months of history per cohort.
- **Cleaning decisions:** 3,296 of 95,655 raw transactions (3.4%, including duplicates) were removed; transactions dated before signup (1.5%) were dropped because the wrong date cannot be identified.
