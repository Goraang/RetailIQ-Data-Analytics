# RetailIQ | E-commerce Revenue & Customer Intelligence

An end-to-end data analytics portfolio case study for a retail growth manager. Analyze recorded sales, customer segments and retention to prioritize investigation and re-engagement.

**Python · Pandas · SQL · SQLite · Streamlit · Plotly**

## Business questions
- Which countries and products contribute most to recorded sales?
- How do monthly sales and cancellation exposure evolve?
- Which high-value customers are candidates for re-engagement?
- How does observed customer retention vary by cohort?

## Quick start (macOS / Python 3.10–3.12 recommended)
```bash
git clone https://github.com/Goraang/RetailIQ-Data-Analytics.git
cd RetailIQ-Data-Analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python pipeline.py
python -m streamlit run app.py
```
If automatic download fails, download the UCI workbook manually and run `python pipeline.py --input '/path/to/Online Retail.xlsx'`.

For a quick synthetic demo, run `python pipeline.py --demo --output demo_output` and select Synthetic demo in the dashboard sidebar. Never treat demo figures as real dataset findings.

## Dataset
Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33

[Source and documentation](https://archive.ics.uci.edu/dataset/352/online+retail): 541,909 invoice lines, December 2010–December 2011. The raw workbook is downloaded locally, not committed to GitHub.

## Architecture
```mermaid
flowchart TD
    A[UCI Online Retail workbook] --> B[Python ETL and quality audit]
    B --> C[SQLite transactions database]
    C --> D[SQL business queries]
    C --> E[RFM and cohort analysis]
    E --> F[Streamlit dashboard]
    D --> G[KPI reconciliation and reporting]
```

## Analytical workflow
1. Extract workbook and validate expected columns. Invoice-line grain, not order grain.
2. Remove exact duplicates (assumption; identical legitimate lines are possible), invalid key/date/quantity/price rows and nonpositive prices. Preserve missing customer IDs for revenue; exclude from RFM and cohorts.
3. Classify positive non-C invoices as sales and negative C invoices as cancellations. Other adjustments are audited but excluded from KPIs. Multiply quantity by unit price in GBP.
4. Load SQLite, index month and customer ID; reconcile gross sales with SQL. Run queries.sql in a SQLite client or Python sqlite3.
5. Aggregate monthly revenue, product and country performance. Compute RFM with percentile ranks (ties share score); recency measured from day after last observed sale. Identify high-value dormant customers for potential outreach, not a churn prediction.
6. Cohort retention: distinct active customers in each month divided by first-observed-purchase cohort size. Zero for observed months with no activity, blank for future months. Partial last month and left-censored first purchase limit interpretation.
7. Streamlit app recomputes metrics for date and country selections. Export at-risk customer list for review.

## Metric definitions
| Metric | Definition |
|---|---|
| Gross sales | Positive sale line values |
| Cancellation value | Absolute negative cancellation line values |
| Net recorded sales | Gross sales minus cancellation value; not accounting revenue or profit |
| AOV | Gross sales divided by distinct sale invoices |
| Cancellation value ratio | Cancellation value divided by gross sales; not matched return probability |
| Known customers | Distinct IDs with sales |
| Repeat customer rate | Known customers with multiple sale invoices divided by known customers |
| Cohort retention | Active customers divided by initial cohort size |

Revenue can include customers lacking IDs. Product codes may include non-merchandise charges; inspect before inventory decisions. No costs or marketing spend are available.

## Repository structure
| File | Purpose |
|---|---|
| pipeline.py | Download, clean, analyze and persist data |
| app.py | Interactive BI dashboard |
| queries.sql | Seven analytical SQL queries |
| tests/test_pipeline.py | Automated fixture checks |
| tests/fixture.csv | Synthetic nine-row test dataset |
| requirements.txt | Python dependencies |

## Validation
Run `python tests/test_pipeline.py` to check duplicate removal, missing customer handling, gross and net sales, invoice counts and cohort zero versus observed repeat behavior. Real data results and dashboard browser rendering were not verified in the creation environment. Once real data runs, inspect output/metrics.json and CSV outputs, run SQL queries, compare totals and review the dashboard. Record numerical findings only after validation.

## Business action hypotheses (not measured findings)
- If revenue is concentrated, review stock availability for true merchandise and dependence on large buyers.
- If high-value dormant customers contribute meaningful historical sales, test a targeted re-engagement campaign with a holdout group.
- If cancellation exposure concentrates in a few products, investigate order fulfilment and product quality; no causal claim is possible from this dataset alone.

## Interview walkthrough
The project implements a repeatable invoice-line ETL pipeline, SQL metric reconciliation, RFM segments, cohort retention in Python, and a filterable dashboard. Missing-ID revenue is separated from customer analysis and cancellation and data-quality assumptions are documented.
