# RetailIQ | E-commerce revenue and customer intelligence

RetailIQ is a reproducible analytics project built from the original [UCI Online Retail dataset](https://archive.ics.uci.edu/dataset/352/online+retail). It converts invoice-line data into a documented SQLite model, checked SQL analyses, customer segments, cohorts, and a Streamlit dashboard.

The project is designed to be easy to explain in an interview: the pipeline makes each cleaning decision visible, business metrics have plain-English definitions, and the dashboard recalculates from the filtered transaction population.

![RetailIQ dashboard overview](assets/dashboard-overview.png)

## What question does this answer?

- Where does recorded sales value come from: countries, product codes, and months?
- How large is cancellation exposure relative to gross sales?
- Which known customers are strong candidates for a re-engagement review?
- Do customer cohorts keep returning after their first observed purchase?

## Quick start

```bash
git clone https://github.com/Goraang/RetailIQ-Data-Analytics.git
cd RetailIQ-Data-Analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python pipeline.py
python -m streamlit run app.py
```

`pipeline.py` downloads and caches the original UCI workbook in `data/` on first use. The workbook and generated outputs are intentionally ignored by Git. If a network is unavailable, supply a local copy with `python pipeline.py --input '/path/to/Online Retail.xlsx'`.

For a small interface-only fixture, run `python pipeline.py --demo --output demo_output` and select **Synthetic demo** in the sidebar. It is never used for the findings below.

## Dashboard

The default view is intentionally decision-oriented: headline sales, order, order-value, and repeat-rate KPIs; a monthly sales comparison; contribution views; customer review records; a cohort heatmap; and an audit/definitions tab. Country and invoice-month filters apply consistently to each view and to the outreach export.

![Customer intelligence view](assets/dashboard-customers.png)

## Dataset and grain

The UCI source contains **541,909 invoice lines** from a UK-based online retailer between December 2010 and December 2011. RetailIQ works at **invoice-line grain**—one row is a product line on an invoice—not at order grain. Amounts are `Quantity × UnitPrice` and are in GBP.

Source: Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33

## Metric definitions

| Metric | Definition | Important boundary |
|---|---|---|
| Gross sales | Sum of positive sale-line values | Not profit or accounting revenue |
| Cancellation value | Absolute value of negative `C`-prefixed invoice lines | Exposure, not a matched return probability |
| Net recorded sales | Gross sales minus cancellation value | Does not include accounting adjustments |
| Average order value | Gross sales ÷ distinct sale invoices | Based on gross rather than net sales |
| Repeat customer rate | Known customers with more than one sale invoice ÷ known customers | Missing customer IDs are excluded |
| Cohort retention | Active known customers ÷ the first-month cohort size | Final observed month is less mature |

## Analytical method

1. **Extract and validate.** The pipeline checks that all eight expected UCI columns exist and parses dates and numeric fields.
2. **Clean with an audit trail.** It removes exact duplicate records, rows with invalid keys/dates/numbers, and non-positive prices. Missing customer IDs remain in revenue reporting but are excluded from customer analysis.
3. **Classify transactions.** Positive non-`C` lines are sales; negative `C`-prefixed lines are cancellations; other adjustments are retained in the audit but excluded from these KPIs.
4. **Persist and reconcile.** Clean data is written to SQLite. The pipeline independently confirms that SQL gross sales agrees with the Python KPI and executes every statement in `queries.sql`.
5. **Analyse.** Customer-level RFM uses recency, invoice frequency, and historical monetary value. Cohorts use the customer’s first observed purchase month.

## Verified findings from the UCI data

The following findings are calculated only after the original UCI workbook has been run through the checked pipeline. They are descriptive observations, not causal claims.

<!-- REAL_DATA_INSIGHTS_START -->
1. **The cleaned source records £10.64m in gross sales and £9.75m in net recorded sales.** Recorded cancellation value is £893,980, or **8.4%** of gross sales. This is a useful guardrail: sales rankings should be reviewed alongside cancellation exposure, not read as profit.
2. **The United Kingdom dominates the recorded sales base.** It contributes **£9.00m (84.6%)** of gross sales; the next-largest countries are the Netherlands (£285k) and EIRE (£283k). International comparisons therefore describe a much smaller base and should not be over-generalised.
3. **Known-customer repeat purchasing is material.** **65.6%** of the 4,338 known customers placed more than one positive-sale invoice. This supports using customer history for prioritisation, while preserving the missing-ID revenue population separately.
4. **Sales accelerated into the 2011 holiday period.** November 2011 is the largest complete month at **£1.50m** in gross sales, versus **£523k** in February. December 2011 is only observed through the 9th, so it is intentionally not used as a like-for-like decline signal.
5. **The sales base is concentrated in both customers and segments.** The top 10 known customers account for **£1.54m (17.3%)** of known-customer sales. The 911 RFM *Champions* account for **£5.68m (63.9%)**. A retention or service issue affecting a few accounts could therefore materially change results.
6. **There is a measurable re-engagement review population.** The relative RFM rules identify **343 at-risk high-value customers** with **£846k** in historical gross sales. This is a ranked outreach list to test with a holdout—not a churn prediction or promised recoverable revenue.
7. **Early repeat behaviour is modest for several mature cohorts.** The January 2011 cohort retains **22.1%** of known customers one month after first observed purchase and **26.6%** after two months. Retention is not a smooth decay, so cohort timing and small/cohort-specific effects should be investigated before proposing a cause.
8. **Product code rankings need operational review before inventory action.** The largest code is **DOT / DOTCOM POSTAGE (£206k)**, followed by *REGENCY CAKESTAND 3 TIER* (£174k). The top-ranked code is a charge rather than merchandise, demonstrating why the dashboard keeps code-level detail and caveats together.
<!-- REAL_DATA_INSIGHTS_END -->

## Data-quality decisions and limits

- Exact duplicate invoice lines are removed. This is a transparent assumption: a legitimate identical repeat line could be removed too.
- Product codes include non-merchandise entries, so product rankings are a starting point for investigation rather than inventory advice.
- Customer identity is missing on some revenue lines; those lines are included in sales but excluded from RFM and cohorts.
- The source starts and ends mid-month, so boundary-month trends and early/late cohort comparisons need extra caution.
- There are no costs, margins, marketing exposures, or fulfilment attributes. This project cannot calculate profitability, campaign lift, or a causal reason for cancellations.

## Project structure

| Path | Purpose |
|---|---|
| `pipeline.py` | UCI download, ETL, audit, SQLite persistence, KPI reconciliation, SQL execution |
| `queries.sql` | Seven executable analytical SQL queries |
| `app.py` | Filterable Streamlit decision dashboard |
| `tests/` | Pytest checks using a clearly labelled synthetic fixture |
| `.github/workflows/tests.yml` | Python 3.10–3.12 test automation |

## Deployment to Streamlit Community Cloud

1. Push this repository to GitHub and open [share.streamlit.io](https://share.streamlit.io/).
2. Choose the repository, branch, and `app.py` as the entry point.
3. Streamlit Cloud installs `requirements.txt`; `runtime.txt` requests Python 3.12.
4. On the first run, the app asks the pipeline to download the UCI workbook. If deployment network policy prevents that, run the pipeline in a permitted environment and adapt the storage layer to a managed data location—do not commit the raw workbook.

## Testing and CI

```bash
python -m pytest -q
python pipeline.py --demo --output demo_output
```

GitHub Actions runs these checks for Python 3.10, 3.11, and 3.12 on every push and pull request. The CI dataset is deliberately synthetic and verifies logic only; it does not create business findings.
