import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import analytics, clean, load, write_outputs


FIXTURE = Path(__file__).with_name("fixture.csv")


def test_cleaning_and_kpis_are_reconciled():
    data, audit = clean(load(FIXTURE))
    kpis, monthly, _, retention, _, _ = analytics(data)

    assert audit["raw_rows"] == 9
    assert audit["exact_duplicates_removed"] == 1
    assert audit["retained_rows"] == 7
    assert kpis["gross_sales"] == 90
    assert kpis["cancellation_value"] == 10
    assert kpis["net_recorded_sales"] == 80
    assert kpis["orders"] == 5
    assert kpis["customers"] == 3
    assert kpis["repeat_customer_rate"] == 1 / 3
    assert retention.loc["2010-12", 1] == 0.5
    assert retention.loc["2010-12", 2] == 0
    assert monthly["gross_sales"].sum() == kpis["gross_sales"]


def test_invalid_input_columns_fail_with_actionable_error():
    raw = pd.DataFrame({"InvoiceNo": ["1"]})
    try:
        clean(raw)
    except ValueError as error:
        assert "missing required columns" in str(error).lower()
    else:
        raise AssertionError("Expected clean to reject an incomplete source schema")


def test_sql_file_executes_against_pipeline_database(tmp_path):
    data, audit = clean(load(FIXTURE))
    outputs = analytics(data)
    write_outputs(tmp_path, data, audit, *outputs)

    validation = json.loads((tmp_path / "sql_validation.json").read_text())
    assert len(validation) == 7
    assert all(result["rows_returned"] > 0 for result in validation.values())
