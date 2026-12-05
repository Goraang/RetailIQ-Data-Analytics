"""Reproducible ETL, quality audit, and analytical outputs for UCI Online Retail.

The source is an invoice-line workbook.  It is deliberately not treated as an
accounting ledger: ``net_recorded_sales`` is positive sale value less recorded
cancellation value, in GBP, and does not represent profit or recognised revenue.
"""
import argparse
import io
import json
import math
import sqlite3
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
UCI_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
COLS = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"]


def load(path: str | Path | None = None) -> pd.DataFrame:
    """Load a supplied CSV/XLSX file, or download/cache the original UCI workbook."""
    if path:
        path = Path(path)
        return pd.read_csv(path) if path.suffix.lower() == ".csv" else pd.read_excel(path)
    raw = ROOT / "data" / "Online Retail.xlsx"
    raw.parent.mkdir(exist_ok=True)
    if not raw.exists():
        with urllib.request.urlopen(UCI_URL, timeout=120) as response:
            payload = response.read()
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            workbook = next(name for name in archive.namelist() if name.lower().endswith(".xlsx"))
            raw.write_bytes(archive.read(workbook))
    return pd.read_excel(raw)


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Validate and classify the invoice-line source while preserving an audit trail."""
    missing = sorted(set(COLS).difference(raw.columns))
    if missing:
        raise ValueError(f"Input is missing required columns: {', '.join(missing)}")

    data = raw[COLS].copy()
    raw_rows = len(data)
    data = data.drop_duplicates()
    duplicates_removed = raw_rows - len(data)

    data["InvoiceDate"] = pd.to_datetime(data["InvoiceDate"], errors="coerce")
    for column in ("Quantity", "UnitPrice"):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=["InvoiceNo", "StockCode", "InvoiceDate", "Quantity", "UnitPrice", "Country"])
    data = data[data["UnitPrice"] > 0].copy()
    data["InvoiceNo"] = data["InvoiceNo"].astype(str).str.strip()
    data["StockCode"] = data["StockCode"].astype(str).str.strip()
    data["Description"] = data["Description"].fillna("Unknown").astype(str).str.strip()
    data["CustomerID"] = pd.to_numeric(data["CustomerID"], errors="coerce").astype("Int64").astype("string")
    is_cancelled_invoice = data["InvoiceNo"].str.upper().str.startswith("C")
    data["kind"] = "other"
    data.loc[(data["Quantity"] > 0) & ~is_cancelled_invoice, "kind"] = "sale"
    data.loc[(data["Quantity"] < 0) & is_cancelled_invoice, "kind"] = "cancellation"
    data["amount"] = data["Quantity"] * data["UnitPrice"]
    data["month"] = data["InvoiceDate"].dt.strftime("%Y-%m")

    audit = {
        "raw_rows": raw_rows,
        "exact_duplicates_removed": duplicates_removed,
        "invalid_or_nonpositive_price_removed": raw_rows - duplicates_removed - len(data),
        "retained_rows": len(data),
        "missing_customer_rows": int(data["CustomerID"].isna().sum()),
        "other_rows": int((data["kind"] == "other").sum()),
        "sale_rows": int((data["kind"] == "sale").sum()),
        "cancellation_rows": int((data["kind"] == "cancellation").sum()),
        "first_invoice_date": data["InvoiceDate"].min().date().isoformat() if len(data) else None,
        "last_invoice_date": data["InvoiceDate"].max().date().isoformat() if len(data) else None,
    }
    assert raw_rows == duplicates_removed + audit["invalid_or_nonpositive_price_removed"] + len(data)
    return data, audit


def analytics(data: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return source-backed KPIs and dashboard-ready aggregates for a selected scope."""
    sales = data[data["kind"] == "sale"].copy()
    cancellations = data[data["kind"] == "cancellation"].copy()
    known_sales = sales.dropna(subset=["CustomerID"]).copy()
    gross_sales = float(sales["amount"].sum())
    cancellation_value = float(-cancellations["amount"].sum())
    orders = int(sales["InvoiceNo"].nunique())
    customer_orders = known_sales.groupby("CustomerID")["InvoiceNo"].nunique()
    repeat_customer_rate = float((customer_orders > 1).mean()) if len(customer_orders) else 0.0
    kpis = {
        "gross_sales": gross_sales,
        "cancellation_value": cancellation_value,
        "net_recorded_sales": gross_sales - cancellation_value,
        "orders": orders,
        "customers": int(known_sales["CustomerID"].nunique()),
        "aov": gross_sales / orders if orders else 0.0,
        "cancellation_value_ratio": cancellation_value / gross_sales if gross_sales else 0.0,
        "repeat_customer_rate": repeat_customer_rate,
    }

    monthly = (
        sales.groupby("month")["amount"].sum().rename("gross_sales").to_frame()
        .join((-cancellations.groupby("month")["amount"].sum()).rename("cancellation_value"), how="outer")
        .fillna(0).sort_index().reset_index()
    )
    monthly["net_recorded_sales"] = monthly["gross_sales"] - monthly["cancellation_value"]

    customers = known_sales.groupby("CustomerID").agg(
        last_purchase=("InvoiceDate", "max"), frequency=("InvoiceNo", "nunique"), monetary=("amount", "sum")
    ).reset_index()
    if len(customers):
        customers["recency"] = (sales["InvoiceDate"].max().normalize() - customers["last_purchase"].dt.normalize()).dt.days + 1
        for column, ascending in (("recency", False), ("frequency", True), ("monetary", True)):
            customers[f"{column}_score"] = (customers[column].rank(pct=True, ascending=ascending) * 5).apply(
                lambda value: max(1, min(5, math.ceil(value)))).astype(int)
        customers["segment"] = "Developing"
        customers.loc[customers["recency_score"] <= 2, "segment"] = "Dormant"
        customers.loc[(customers["recency_score"] <= 2) & (customers["monetary_score"] >= 4), "segment"] = "At-risk high value"
        customers.loc[(customers["recency_score"] >= 4) & (customers["frequency_score"] >= 4) & (customers["monetary_score"] >= 4), "segment"] = "Champions"
    else:
        customers["segment"] = pd.Series(dtype=str)

    known_sales["period"] = known_sales["InvoiceDate"].dt.to_period("M")
    known_sales["cohort"] = known_sales.groupby("CustomerID")["period"].transform("min")
    known_sales["age"] = (known_sales["period"].dt.year - known_sales["cohort"].dt.year) * 12 + known_sales["period"].dt.month - known_sales["cohort"].dt.month
    cohort_sizes = known_sales.groupby(["cohort", "age"])["CustomerID"].nunique().unstack()
    retention = cohort_sizes.div(cohort_sizes[0], axis=0) if 0 in cohort_sizes else cohort_sizes
    if len(retention):
        last_period = sales["InvoiceDate"].max().to_period("M")
        retention = retention.reindex(columns=range((last_period.ordinal - known_sales["cohort"].min().ordinal) + 1))
        for cohort in retention.index:
            observed = [age for age in retention.columns if cohort + int(age) <= last_period]
            retention.loc[cohort, observed] = retention.loc[cohort, observed].fillna(0)
        retention.index = retention.index.astype(str)
    products = sales.groupby("StockCode").agg(revenue=("amount", "sum"), description=("Description", "first")).sort_values("revenue", ascending=False).reset_index()
    countries = sales.groupby("Country")["amount"].sum().sort_values(ascending=False).rename("revenue").reset_index()
    return kpis, monthly, customers, retention, products, countries


def validate_sql_queries(database: Path, sql_file: Path | None = None) -> dict:
    """Execute every SELECT/CTE statement in queries.sql and return row counts.

    This turns the SQL file into a testable project asset instead of documentation
    that can silently drift away from the pipeline schema.
    """
    statements = (sql_file or ROOT / "queries.sql").read_text().split(";")
    results = {}
    with sqlite3.connect(database) as connection:
        for number, statement in enumerate(statements, start=1):
            sql = "\n".join(line for line in statement.splitlines() if not line.strip().startswith("--")).strip()
            if not sql:
                continue
            rows = connection.execute(sql).fetchall()
            results[f"query_{number}"] = {"rows_returned": len(rows)}
    return results


def write_outputs(output_dir: Path, data: pd.DataFrame, audit: dict, kpis: dict, monthly: pd.DataFrame, customers: pd.DataFrame,
                  retention: pd.DataFrame, products: pd.DataFrame, countries: pd.DataFrame) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(json.dumps({"audit": audit, "kpis": kpis}, indent=2))
    for name, frame in (("monthly", monthly), ("customers", customers), ("retention", retention), ("products", products), ("countries", countries)):
        frame.to_csv(output_dir / f"{name}.csv", index=name == "retention")
    with sqlite3.connect(output_dir / "retail.sqlite") as connection:
        data.to_sql("transactions", connection, index=False, if_exists="replace")
        connection.execute("CREATE INDEX IF NOT EXISTS ix_month ON transactions(month)")
        connection.execute("CREATE INDEX IF NOT EXISTS ix_customer ON transactions(CustomerID)")
        sql_gross = connection.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE kind = 'sale'").fetchone()[0]
        assert abs(sql_gross - kpis["gross_sales"]) < 0.01
    sql_validation = validate_sql_queries(output_dir / "retail.sqlite")
    (output_dir / "sql_validation.json").write_text(json.dumps(sql_validation, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="CSV or XLSX input; defaults to the cached/downloaded UCI workbook")
    parser.add_argument("--output", default="output")
    parser.add_argument("--demo", action="store_true", help="Use the small synthetic fixture; never use its values as findings")
    args = parser.parse_args()
    if args.demo and not args.input:
        args.input = str(ROOT / "tests" / "fixture.csv")
    raw = load(args.input)
    data, audit = clean(raw)
    kpis, monthly, customers, retention, products, countries = analytics(data)
    audit["source"] = "SYNTHETIC TEST FIXTURE" if args.demo else (str(args.input) if args.input else UCI_URL)
    output_dir = ROOT / args.output
    write_outputs(output_dir, data, audit, kpis, monthly, customers, retention, products, countries)
    print(json.dumps({"audit": audit, "kpis": kpis}, indent=2))


if __name__ == "__main__":
    main()
