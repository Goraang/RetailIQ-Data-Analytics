import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import analytics, clean, load, write_outputs


ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_loads_the_labelled_synthetic_demo():
    """Exercise the dashboard's rendered widget tree without claiming demo values are real."""
    data, audit = clean(load(ROOT / "tests" / "fixture.csv"))
    audit["source"] = "SYNTHETIC TEST FIXTURE"
    write_outputs(ROOT / "demo_output", data, audit, *analytics(data))

    app = AppTest.from_file(ROOT / "app.py").run(timeout=30)
    app.radio[0].set_value("Synthetic demo").run(timeout=30)

    assert not app.exception
    assert [metric.label for metric in app.metric] == [
        "Gross sales", "Net recorded sales", "Orders", "Average order value", "Repeat customer rate"
    ]
    assert len(app.tabs) == 4
