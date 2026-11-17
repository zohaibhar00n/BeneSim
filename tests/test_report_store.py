"""Report items and saved cases are plain dicts that survive a JSON round trip."""

import json

from streamlit.testing.v1 import AppTest


def store_report_and_case() -> None:
    """Runs inside AppTest: add one report item and save one case."""
    import numpy as np
    import pandas as pd

    from ui.cases import save_case
    from ui.charts import size_curve_chart
    from ui.report import add_to_report, make_report_item

    sizes = np.array([1000.0, 500.0, 250.0])
    _, chart = size_curve_chart({"Feed": {"x": sizes, "y": np.array([90.0, 50.0, np.nan])}})
    inputs = [("Feed rate", np.float64(552.27), "t/h"), ("Classes", np.int64(3), "")]
    results = {"D80": (np.float64(1074.2), "um")}
    table = pd.DataFrame({"Size (um)": sizes, "Passing (%)": [90.0, 50.0, 20.0]})
    item = make_report_item("demo", "Demo", "King Ch. 2", inputs, results,
                            tables={"Sizes": table}, charts=[chart],
                            equations=[{"label": "Rosin-Rammler (King Eq. 2.2)",
                                        "latex": "P = 1 - e^{-(D/D_{63.2})^\\lambda}",
                                        "values": {"lam": (0.84, "")}}],
                            check_ids=["T-2.1"])
    add_to_report(item)
    save_case("demo", "Base case", inputs, results, [chart])


def run_store() -> AppTest:
    """Run the store function once and return the finished AppTest."""
    at = AppTest.from_function(store_report_and_case, default_timeout=30).run()
    assert not at.exception
    return at


def test_report_item_survives_json_round_trip() -> None:
    at = run_store()
    items = at.session_state["report_items"]
    assert len(items) == 1
    item = items[0]
    assert isinstance(item, dict)
    assert json.loads(json.dumps(item)) == item
    assert item["results"] == [{"name": "D80", "value": 1074.2, "unit": "um"}]
    assert item["charts"][0]["series"][0]["y"][2] is None  # NaN stored as None
    assert item["tables"]["Sizes"]["columns"] == ["Size (um)", "Passing (%)"]
    assert item["check_ids"] == ["T-2.1"]
    assert item["time"]


def test_saved_case_survives_json_round_trip() -> None:
    at = run_store()
    case = at.session_state["cases"][0]
    assert isinstance(case, dict)
    assert json.loads(json.dumps(case)) == case
    assert case["name"] == "Base case"
    assert case["inputs"][1] == {"name": "Classes", "value": 3, "unit": ""}
    assert case["time"]
