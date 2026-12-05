"""Streamlit dashboard for the reproducible RetailIQ analytical outputs."""
import json
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from pipeline import analytics

st.set_page_config(page_title="RetailIQ | Revenue intelligence", page_icon="📈", layout="wide", initial_sidebar_state="expanded")
ROOT = Path(__file__).resolve().parent
PALETTE = ["#2563EB", "#14B8A6", "#F59E0B", "#8B5CF6", "#EF4444", "#64748B"]


def money(value: float) -> str:
    return f"£{value:,.0f}"


@st.cache_data(show_spinner=False)
def load_transactions(database: str) -> pd.DataFrame:
    with sqlite3.connect(database) as connection:
        return pd.read_sql_query("SELECT * FROM transactions", connection, parse_dates=["InvoiceDate"])


def chart_layout(figure, height=360):
    figure.update_layout(height=height, margin=dict(l=8, r=8, t=52, b=8), legend_title_text="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="#E2E8F0")
    return figure


st.title("RetailIQ")
st.caption("Revenue and customer intelligence from the UCI Online Retail invoice-line dataset")

with st.sidebar:
    st.header("Analysis scope")
    mode = st.radio("Dataset", ["UCI real data", "Synthetic demo"], help="The demo is only for testing the interface; it is not business evidence.")
    output = ROOT / ("output" if mode == "UCI real data" else "demo_output")
    if not (output / "metrics.json").exists():
        st.info("Run `python pipeline.py` for UCI data or `python pipeline.py --demo --output demo_output` for the fixture.")
        st.stop()
    meta = json.loads((output / "metrics.json").read_text())
    st.caption(f"Source: {meta['audit']['source']}")
    if mode == "Synthetic demo":
        st.warning("Synthetic fixture — do not treat values as business findings.")
    data = load_transactions(str(output / "retail.sqlite"))
    countries = st.multiselect("Countries", sorted(data["Country"].unique()), help="Leave empty to include every country.")
    months = sorted(data["month"].unique())
    start_month, end_month = st.select_slider("Invoice month", options=months, value=(months[0], months[-1]))
    st.divider()
    st.caption("All KPIs recalculate for the filters. Customer and cohort measures exclude missing customer IDs; revenue does not.")

filtered = data[data["month"].between(start_month, end_month)].copy()
if countries:
    filtered = filtered[filtered["Country"].isin(countries)].copy()
if not (filtered["kind"] == "sale").any():
    st.info("No sales match this selection. Expand the month range or country scope.")
    st.stop()

kpis, monthly, customers, retention, products, country_sales = analytics(filtered)
previous_gross = None
if len(monthly) > 1:
    previous_gross = (monthly.iloc[-1]["gross_sales"] - monthly.iloc[-2]["gross_sales"]) / monthly.iloc[-2]["gross_sales"] if monthly.iloc[-2]["gross_sales"] else None

metric_columns = st.columns(5)
metric_columns[0].metric("Gross sales", money(kpis["gross_sales"]), help="Positive sale-line value before cancellations.")
metric_columns[1].metric("Net recorded sales", money(kpis["net_recorded_sales"]), help="Gross sales less recorded cancellation value; not accounting revenue or profit.")
metric_columns[2].metric("Orders", f"{kpis['orders']:,}", help="Distinct positive sale invoices.")
metric_columns[3].metric("Average order value", f"£{kpis['aov']:,.2f}", help="Gross sales divided by distinct sale invoices.")
metric_columns[4].metric("Repeat customer rate", f"{kpis['repeat_customer_rate']:.1%}", help="Known customers with more than one sale invoice, divided by known customers.")
st.caption(f"Cancellation value: {money(kpis['cancellation_value'])} ({kpis['cancellation_value_ratio']:.1%} of gross sales) · Known customers: {kpis['customers']:,}")

overview, customer_tab, retention_tab, quality_tab = st.tabs(["Overview", "Customer intelligence", "Cohort retention", "Data quality & definitions"])
with overview:
    revenue_chart = px.line(monthly, x="month", y=["gross_sales", "net_recorded_sales"], markers=True, color_discrete_sequence=PALETTE,
                            labels={"value": "GBP", "month": "Invoice month", "variable": "Metric"}, title="Monthly gross and net recorded sales")
    st.plotly_chart(chart_layout(revenue_chart, 390), width="stretch", config={"displaylogo": False})
    left, right = st.columns(2)
    with left:
        product_chart = px.bar(products.head(10).sort_values("revenue"), x="revenue", y="description", orientation="h", color_discrete_sequence=[PALETTE[0]],
                               labels={"revenue": "Gross sales (GBP)", "description": "Product description"}, title="Top 10 product codes by gross sales")
        st.plotly_chart(chart_layout(product_chart), width="stretch", config={"displaylogo": False})
    with right:
        country_chart = px.bar(country_sales.head(10).sort_values("revenue"), x="revenue", y="Country", orientation="h", color_discrete_sequence=[PALETTE[1]],
                               labels={"revenue": "Gross sales (GBP)"}, title="Top 10 countries by gross sales")
        st.plotly_chart(chart_layout(country_chart), width="stretch", config={"displaylogo": False})
    cancellation_chart = px.bar(monthly, x="month", y="cancellation_value", color_discrete_sequence=[PALETTE[4]],
                                labels={"cancellation_value": "Cancellation value (GBP)", "month": "Invoice month"}, title="Recorded cancellation value by month")
    st.plotly_chart(chart_layout(cancellation_chart, 320), width="stretch", config={"displaylogo": False})
    st.caption("Product codes can include non-merchandise charges. Cancellation value is exposure, not a matched return rate.")

with customer_tab:
    st.caption("RFM segments are relative to the selected scope. They prioritise outreach candidates; they are not churn predictions.")
    if len(customers):
        segment_summary = customers.groupby("segment", as_index=False).agg(customers=("CustomerID", "size"), gross_sales=("monetary", "sum")).sort_values("gross_sales", ascending=False)
        segment_chart = px.bar(segment_summary, x="segment", y="gross_sales", color="segment", hover_data=["customers"], color_discrete_sequence=PALETTE,
                               labels={"gross_sales": "Historical gross sales (GBP)", "segment": "RFM segment"}, title="Customer value by RFM segment")
        st.plotly_chart(chart_layout(segment_chart), width="stretch", config={"displaylogo": False})
        at_risk = customers[customers["segment"] == "At-risk high value"].sort_values("monetary", ascending=False)
        st.subheader("At-risk high-value customers")
        st.dataframe(at_risk, width="stretch", hide_index=True, column_config={"monetary": st.column_config.NumberColumn("Historical gross sales", format="£%.2f")})
        st.download_button("Download outreach review list", at_risk.to_csv(index=False), "reengagement_review.csv", "text/csv")
    else:
        st.info("No known customers are available for the selected scope.")

with retention_tab:
    st.caption("A cohort is customers whose first observed purchase falls in the same month. Retention is active customers divided by the initial cohort size. Blank cells are not yet observable.")
    if len(retention):
        retention_chart = px.imshow(retention, aspect="auto", zmin=0, zmax=1, color_continuous_scale="Blues", text_auto=".0%",
                                    labels={"x": "Months since first purchase", "y": "First observed purchase month", "color": "Retention"}, title="Monthly cohort retention")
        st.plotly_chart(chart_layout(retention_chart, 500), width="stretch", config={"displaylogo": False})
    else:
        st.info("No known-customer cohorts are available for the selected scope.")

with quality_tab:
    st.subheader("Source quality audit")
    st.json(meta["audit"])
    st.subheader("Metric guardrails")
    st.markdown("""
    - **Gross sales** counts positive sale-line value. **Net recorded sales** subtracts recorded cancellation value; neither is profit.
    - Revenue includes lines without a customer ID. Customer-level metrics and cohorts exclude them.
    - Exact duplicate lines are removed as a documented data-cleaning assumption; identical legitimate lines could therefore be undercounted.
    - The first and last source months are incomplete coverage boundaries, so month-over-month and cohort comparisons need caution.
    """)
    st.subheader("SQL validation")
    sql_results = output / "sql_validation.json"
    if sql_results.exists():
        st.dataframe(pd.DataFrame(json.loads(sql_results.read_text())).T.rename_axis("query"), width="stretch")
