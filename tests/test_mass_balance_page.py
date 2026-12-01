"""The Mass balance page in AppTest: every mode with its example loaded, the gross-error warning,
and the calibrated cyclone offered on the Hydrocyclone page and in the grinding circuit."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.templates import TEMPLATES, fig_10_1_spec

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "mass_balance.py"


def page(mode: str) -> AppTest:
    """The page in `mode` with its example (or the demo survey) loaded."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    assert not app.exception
    app.segmented_control(key="mass_balance_mode").set_value(mode).run()
    app.button(key="mass_balance_demo" if mode == "cyclone" else "mass_balance_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> dict[str, str]:
    """Card label -> shown value."""
    return {m.label: m.value for m in app.metric}


def item(app: AppTest) -> dict:
    """Press Add to report and return the stored item."""
    app.button(key="mass_balance_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(report_item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in report_item["results"] if r["name"] == name)


def test_flow_reconciliation_grinding_survey() -> None:
    app = page("flows")
    shown = cards(app)
    assert "4.175" in shown["Global test J"]
    assert "Pass" in shown["Test result"]
    assert not app.error and not app.warning
    stored = item(app)
    assert result(stored, "Reconciled fresh feed") == pytest.approx(163.217, rel=1e-4)
    assert len(app.get("plotly_chart")) == 2  # bar chart and the flowsheet diagram


def test_flow_gross_error_and_every_network() -> None:
    app = page("flows")
    table = app.session_state["mass_balance_flows_saved"].copy()
    overflow = table["Stream"] == "cyclone overflow"
    table.loc[overflow, "Measured flow (t/h)"] = 140.0
    table.loc[overflow, "Sigma (t/h)"] = 2.8  # 2 % of the new value
    app.session_state["mass_balance_flows_saved"] = table
    app.session_state["mass_balance_version"] += 1
    app.run()
    assert "27.63" in cards(app)["Global test J"]
    assert "Gross error" in cards(app)["Test result"]
    assert "cyclone overflow" in app.warning[0].value
    app.selectbox(key="mass_balance_source").set_value("single").run()
    assert "0.6667" in cards(app)["Global test J"]
    for source in [f"template:{k}" for k in TEMPLATES]:
        app.selectbox(key="mass_balance_source").set_value(source).run()
        assert not app.exception and not app.error, source


def test_node_with_assays() -> None:
    app = page("node")
    shown = cards(app)
    assert shown["Split C/F"] == "0.08281"
    assert shown["Recovery"] == "89.9 %"
    assert shown["Enrichment ratio"] == "10.86"
    assert shown["Split s (components)"] == "0.2375"
    stored = item(app)
    assert result(stored, "Recovery of Component 1") == pytest.approx(72.643, abs=1e-3)


def test_cyclone_survey_and_calibration() -> None:
    app = page("cyclone")
    shown = cards(app)
    assert shown["Underflow split U/F"] == "0.6134"
    assert shown["Cut size d50c"] == "250.6 µm"
    assert shown["kS"] == "1.903" and shown["kD"] == "1.043" and shown["kL"] == "0.3566"
    assert len(app.warning) == 1  # one class with c above 1, drawn hollow
    assert len(app.get("plotly_chart")) == 3
    stored = item(app)
    assert result(stored, "RMS of % passing") == pytest.approx(0.354, abs=0.01)
    app.button(key="mass_balance_use_calibration").click().run()
    assert app.session_state["calibrated_cyclone"]["kS"] == pytest.approx(1.903, rel=1e-3)


def test_pasted_survey() -> None:
    app = page("cyclone")
    lines = ["mesh_um feed underflow overflow", "1000 100 100 100", "500 80 60 98", "250 50 30 85",
             "125 20 10 40"]
    app.text_area(key="mass_balance_paste").input("\n".join(lines)).run()
    app.button(key="mass_balance_use_paste").click().run()
    assert not app.exception
    assert len(app.session_state["mass_balance_survey_saved"]) == 4


def test_calibrated_cyclone_on_other_pages() -> None:
    hydro = AppTest.from_file(str(ROOT / "app_pages" / "hydrocyclone.py"), default_timeout=60)
    hydro.session_state["calibrated_cyclone"] = {"kS": 1.903, "kD": 1.043, "kL": 0.3566, "source": "test"}
    hydro.run()
    hydro.button(key="hydrocyclone_example").click().run()
    hydro.segmented_control(key="hydrocyclone_factor_source").set_value("survey").run()
    assert not hydro.exception
    assert cards(hydro)["Cut size d50c"] != "243.7 µm"
    flowsheet = AppTest.from_file(str(ROOT / "app_pages" / "flowsheet.py"), default_timeout=120)
    flowsheet.session_state["calibrated_cyclone"] = {"kS": 1.903, "kD": 1.043, "kL": 0.3566, "source": "test"}
    flowsheet.run()
    assert not flowsheet.exception
    assert flowsheet.segmented_control(key="flowsheet_grinding_cyclones_factor_source").value == "entered"


def test_builder_flowsheet_is_offered() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=60)
    app.session_state["flowsheet_builder_spec"] = fig_10_1_spec()
    app.run()
    app.selectbox(key="mass_balance_source").set_value("builder").run()
    assert not app.exception and not app.error
    assert "Pass" in cards(app)["Test result"]
    assert len(app.get("plotly_chart")) == 2


def test_flow_table_shows_the_uncertainty() -> None:
    """P26: reconciled +- 1 sd, 95 % interval and the sd ratio, on the page and in the export."""
    app = page("flows")
    assert any("known more precisely than it was measured" in c.value for c in app.caption)
    streams = item(app)["tables"]["Streams"]
    columns = streams["columns"]
    for name in ("Reconciled (t/h)", "+- 1 sd (t/h)", "95 % interval (t/h)", "sd after / sd before"):
        assert name in columns
    rows = {row[columns.index("Stream")]: row for row in streams["rows"]}
    fresh = rows["fresh feed"]
    assert fresh[columns.index("+- 1 sd (t/h)")] == pytest.approx(2.2656, rel=1e-4)
    assert fresh[columns.index("95 % interval (t/h)")] == "158.8 to 167.7"
    assert all(row[columns.index("sd after / sd before")] < 1.0 for row in rows.values())
