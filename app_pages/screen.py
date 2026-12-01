"""Vibrating screen: undersize, oversize and efficiency with the Karra model, King (2012)
Sec. 4.2."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.screen import TABLE_10_1, partition, screen_karra
from models.sizes import read_size_csv
from models.stream import Stream
from models.units import to_display, to_metric, unit
from ui.charts import bar_chart, line_chart, partition_chart, show_chart, size_curve_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.inputs import (UnitField, book_feeds, feed_editor, feed_example_values, feed_units_changed,
                       is_book_feed)
from ui.layout import (Kpi, check_panel, empty_state, example_badge, example_button, kpi_grid, kpi_row,
                       page_actions,
                       page_header, result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "screen"
read_book_csv = st.cache_data(read_size_csv, show_spinner=False)  # King Table 10.1, read once per column
TITLE = "Vibrating screen"
PURPOSE = "Undersize, oversize and efficiency of a vibrating screen"
KING_REF = "King Sec. 4.2, Karra model, Eq. 4.30-4.48"
FEED = page_key(PAGE, "feed")
BOOK_FEED = "King Table 10.1"
CHECK_IDS = ["EX-10.1"]
DECKS = {1: "1 (top deck)", 2: "2", 3: "3", 4: "4"}
MODES = {"dry": "Dry", "wet": "Wet"}
WHAT_IF_WIDTHS = np.linspace(0.25, 3.0, 45)  # multiples of the current screen width
STREAMS = {"Feed": "feed", "Oversize": "product1", "Undersize": "product2"}


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


FIELDS: dict[str, UnitField] = {
    "aperture": UnitField(key("aperture"), "Aperture", "size_mm", 1.0, 250.0, 1.0,
                          "Opening h of the woven wire cloth.", ("%.2f", "%.3f")),
    "wire": UnitField(key("wire"), "Wire diameter", "size_mm", 0.0, 50.0, 0.5,
                      "Diameter dw of the wire of the cloth.", ("%.2f", "%.3f")),
    "length": UnitField(key("length"), "Screen length", "length", 0.5, 20.0, 0.1,
                        "Length of the screen deck.", ("%.3f", "%.2f")),
    "width": UnitField(key("width"), "Screen width", "length", 0.05, 10.0, 0.05,
                       "Width of the screen deck. King Example 10.1 uses 0.8 ft (Fig. 10.5).",
                       ("%.3f", "%.2f")),
    "bulk_density": UnitField(key("bulk_density"), "Bulk density", "density_kg_m3", 300.0, 4000.0,
                              10.0, "Bulk density of the feed; F = bulk density/1,600 kg/m3.",
                              ("%.0f", "%.1f")),
}
# King Example 10.1 as the book gives it: in, ft and lb/ft3 (imperial units).
EXAMPLE_IMPERIAL = {"aperture": 1.25, "wire": 0.5, "length": 16.0, "width": 0.8,
                    "bulk_density": 110.0}
EXAMPLE_OTHER = {key("angle"): 20.0, key("deck"): 1, key("mode"): "dry"}

TEX = {
    "ht": r"h_T = (h + d_w)\cos\theta - d_w",
    "a": r"A = \left\{\begin{array}{ll} 12.13\,h_T^{0.32} - 10.3 & h_T < 51\text{ mm} \\"
         r" 0.34\,h_T + 14.41 & h_T \ge 51\text{ mm} \end{array}\right\}"
         r" \times \frac{\text{open area}}{21.5\log_{10}h + 37}, \qquad"
         r" \text{open area} = 100\left(\frac{h}{h + d_w}\right)^2",
    "b": r"B = \left\{\begin{array}{ll} 1.6 - 1.2\,Q & Q \le 0.87 \\ 4.275 - 4.25\,Q & Q > 0.87"
         r" \end{array}\right. \qquad Q = 1 - P(h_T)",
    "c": r"C = \left\{\begin{array}{ll} 0.7 + 1.2\,X & X \le 0.3 \\ 2.053\,X^{0.564} &"
         r" 0.3 < X \le 0.55 \\ 3.35\,X^{1.37} & 0.55 < X \le 0.8 \\ 5.0\,X - 1.5 & X > 0.8"
         r" \end{array}\right. \qquad X = P(0.5\,h_T)",
    "def": r"D = 1.1 - 0.1\,S, \qquad E = 1.0\ \text{(dry; wet: from } T = 1.26\,h_T\text{)},"
           r" \qquad F = \frac{\rho_{bulk}}{1600}",
    "gc": r"G_c = 0.975\,(1 - N)^{0.511}, \qquad N = P(1.25\,h_T) - P(0.75\,h_T)",
    "k": r"K = \frac{W\,P(h_T)/\text{area}}{A\,B\,C\,D\,E\,F}",
    "d50": r"d_{50} = \frac{h_T\,G_c}{K^{0.148}}",
    "c_dp": r"c(d_p) = 1 - \exp\left[-0.693\left(\frac{d_p}{d_{50}}\right)^{5.9}\right]",
    "auf": r"T_h = A\,B\,C\,D\,E\,F\,G_c \times \text{area}, \qquad \text{efficiency} ="
           r" \frac{U}{W\,P(h)}, \qquad AUF = \frac{W\,P(h)\times\text{efficiency}}{T_h}",
}
NOTES = """
- **Model (King Sec. 4.2, Eq. 4.30-4.48):** the Karra model of a vibrating screen with
  woven wire cloth. c(dp) is the fraction of the feed of size dp that goes to the oversize;
  every particle type of a size class splits alike.
- **P(x)** is the fraction of the feed passing size x, interpolated linearly against
  ln(size) between the feed's % passing at its meshes.
- **Effective aperture** hT = (h + dw)·cos θ − dw (Eq. 4.31), with h, hT and dw in mm.
- **Capacity factors:** A (basic capacity in t/h per m², corrected by the actual open area
  100·(h/(h + dw))² over the standard open area 21.5·log10(h) + 37), B (fraction Q of the
  feed coarser than hT), C (fraction X finer than 0.5·hT), D = 1.1 − 0.1·S (deck S, 1 = top
  deck), E (1.0 dry; wet from T = 1.26·hT in ten ranges), F = bulk density/1,600 kg/m³,
  Gc = 0.975·(1 − N)^0.511 with the near-size fraction N = P(1.25·hT) − P(0.75·hT) (Eq. 4.40).
- **Cut size:** K = (feed rate·P(hT)/area)/(A·B·C·D·E·F) (Eq. 4.42), d50 = hT·Gc/K^0.148
  (Eq. 4.43), c(dp) = 1 − exp(−0.693·(dp/d50)^5.9) at the representative size of each
  class (Eq. 4.41).
- **Performance:** Th = A·B·C·D·E·F·Gc·area; efficiency = undersize rate/(feed rate·P(h));
  AUF = feed rate·P(h)·efficiency/Th. **AUF above 1 means the screen is overloaded.**
- **Water:** wet, all the water goes to the undersize; dry, it stays with the oversize.
- **Limits:** the model needs feed finer than hT, and hT large enough for A to be positive
  (about 0.6 mm). Below the feed's smallest mesh, P is held at the passing of that mesh
  (the page warns). The Equations tab uses the model's units: mm, t/h, m² and kg/m³.
- **Book example:** King Example 10.1, a dry feed of 99.4 short t/h (Table 10.1) on a
  16 ft long screen. Fig. 10.5 (the simulator form) gives the width as 0.8 ft, the text
  0.88 ft; 0.8 ft reproduces the book's result.
"""


class Inputs(NamedTuple):
    """The settings in model units: mm, degrees, m, kg/m3; imperial = units shown."""

    feed: Stream | None
    aperture_mm: float
    wire_mm: float
    angle_deg: float
    length_m: float
    width_m: float
    bulk_density: float
    deck: int
    wet: bool
    imperial: bool

    def run(self, width_m: float | None = None) -> tuple[Stream, Stream, dict[str, Any]]:
        """The screen of these settings (or with another width in m), King Eq. 4.30-4.48."""
        return screen_karra(self.feed, self.aperture_mm, self.wire_mm, self.angle_deg, self.length_m,
                            width_m or self.width_m, self.bulk_density, self.deck, self.wet)

    def show(self, value: float | np.ndarray, quantity: str) -> Any:
        """A metric value (or array) in the unit system shown."""
        return to_display(value, quantity, self.imperial)

    def unit(self, quantity: str) -> str:
        """Plain unit name of `quantity` in the unit system shown."""
        return unit(quantity, self.imperial)


def example_values(imperial: bool) -> dict[str, Any]:
    """Widget values of King Example 10.1 in the unit system shown."""
    values = {FIELDS[name].key: value if imperial else float(to_metric(value, FIELDS[name].quantity, True))
              for name, value in EXAMPLE_IMPERIAL.items()}
    return {**values, **EXAMPLE_OTHER,
            **feed_example_values(FEED, book_feeds()[BOOK_FEED], imperial)}


def units_changed() -> None:
    """Unit switch callback: convert every stored input into the newly chosen system."""
    imperial = bool(st.session_state[key("imperial")])
    for field in FIELDS.values():
        field.convert(imperial)
    feed_units_changed(FEED, book_feeds()[BOOK_FEED], imperial)


def settings() -> Inputs:
    """The settings panel: book example, unit switch, feed, equipment and operation."""
    imperial = bool(st.session_state.get(key("imperial"), False))
    example = example_values(imperial)
    for name, value in example.items():
        if not name.startswith(FEED):  # the feed editor starts itself (stored feed first)
            st.session_state.setdefault(name, value)
    example_button(key("example"), example)
    st.toggle(unit_symbol("Imperial units (short t/h, in, ft, lb/ft3)"), key=key("imperial"),
              on_change=units_changed,
              help=unit_symbol("Show inputs and results in imperial units: 1 short ton = 0.90718474 t, "
                               "1 in = 25.4 mm, 1 ft = 0.3048 m, 1 lb/ft3 = 16.018463 kg/m3. The case "
                               "stays the same; only the units change."))
    feed = feed_editor(FEED, book_feeds()[BOOK_FEED], imperial=imperial, prefer_stored=True)
    with section("Equipment", ":material/grid_on:"):
        aperture = FIELDS["aperture"].show(imperial)
        wire = FIELDS["wire"].show(imperial)
        angle = st.number_input(unit_symbol("Deck angle (deg)"), 0.0, 45.0, step=1.0, format="%.1f",
                                key=key("angle"), help="Slope of the deck, theta.")
        length = FIELDS["length"].show(imperial)
        width = FIELDS["width"].show(imperial)
        deck = st.selectbox("Deck position", list(DECKS), format_func=DECKS.get, key=key("deck"),
                            help="Deck S, counted from the top: D = 1.1 - 0.1 S.")
    with section("Operating conditions", ":material/settings:"):
        bulk = FIELDS["bulk_density"].show(imperial)
        mode = st.segmented_control("Screening", list(MODES), format_func=MODES.get, required=True,
                                    key=key("mode"), help="Wet screening uses the wet factor E and "
                                    "sends all the water to the undersize.")
    return Inputs(feed, aperture, wire, angle, length, width, bulk, int(deck), mode == "wet", imperial)


def stream_passing(stream: Stream) -> np.ndarray:
    """% passing at each mesh; empty (NaN) for a stream without solids."""
    return stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)


def partition_curve(inp: Inputs, r: dict[str, Any]) -> dict:
    """Chart 1: c(dp) in % against size, with the cut size d50 marked."""
    sizes_mm = np.geomspace(r["d50"] / 3.0, r["d50"] * 3.0, 121)
    size = inp.unit("size_mm")
    fig, data = partition_chart(
        inp.show(sizes_mm, "size_mm"),
        {"Karra model (Eq. 4.41)": {"y": 100.0 * partition(sizes_mm, r["d50"]), "role": "product1"}},
        {"Cut size d50": {"x": [inp.show(r["d50"], "size_mm")], "y": [50.0], "role": "extra"}},
        title="Partition curve: share of each size that goes to the oversize",
        y_title="Partition to oversize (%)", x_title=f"Particle size ({size})")
    show_chart(fig, data, key=key("chart_partition"))
    return data


def size_curves(inp: Inputs, streams: dict[str, Stream], book: bool) -> dict:
    """Chart 2: feed, oversize and undersize % passing, with Table 10.1 when it is the feed."""
    curves = {name: {"x": inp.show(s.grid.meshes / 1000.0, "size_mm"), "y": stream_passing(s),
                     "role": STREAMS[name]} for name, s in streams.items()}
    if book:
        for name, role in STREAMS.items():
            meshes, measured = read_book_csv(TABLE_10_1, name.lower())
            curves[f"{name}, King Table 10.1"] = {"x": inp.show(meshes / 1000.0, "size_mm"),
                                                  "y": measured, "role": role, "markers": True}
    fig, data = size_curve_chart(curves, title="Size distributions of the feed and products",
                                 x_title=f"Particle size ({inp.unit('size_mm')})")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def factor_chart(inp: Inputs, r: dict[str, Any]) -> dict:
    """Chart 3: the basic capacity A in a card (it carries a capacity unit and is about 18), then
    the dimensionless factors B to G (G = Gc, near 1) as bars."""
    kpi_grid([Kpi("Basic capacity A", inp.show(r["A"], "capacity"), inp.unit("capacity"),
                  "Karra factor A: capacity per unit of screen area; B to G below scale it.")],
             columns=4, key="screen-factor-a")
    fig, data = bar_chart(["B", "C", "D", "E", "F", "G = Gc"], [*(r[name] for name in "BCDEF"), r["Gc"]],
                          "Karra factors B to G", x_title="Factor", y_title="Factor value (-)")
    show_chart(fig, data, key=key("chart_factors"))
    return data


def what_if(inp: Inputs) -> pd.DataFrame:
    """Efficiency and AUF for widths from 0.25 to 3 times the current width."""
    rows = []
    for width in WHAT_IF_WIDTHS * inp.width_m:
        _, _, r = inp.run(width)
        rows.append({f"Width ({inp.unit('length')})": inp.show(width, "length"),
                     "Efficiency (%)": 100.0 * r["efficiency"], "AUF (-)": r["AUF"]})
    return pd.DataFrame(rows)


def what_if_charts(inp: Inputs, r: dict[str, Any], table: pd.DataFrame) -> list[dict]:
    """Chart 4: efficiency and AUF against screen width, this screen marked."""
    x_title, widths = table.columns[0], table.iloc[:, 0]
    here = inp.show(inp.width_m, "length")
    efficiency = {"Karra model": {"y": table["Efficiency (%)"], "role": "product1"},
                  "This screen": {"x": [here], "y": [100.0 * r["efficiency"]], "role": "extra",
                                  "markers": True}}
    auf = {"Karra model": {"y": table["AUF (-)"], "role": "product3"},
           "AUF = 1 (above: overloaded)": {"y": np.ones(len(widths)), "role": "feed", "dash": True},
           "This screen": {"x": [here], "y": [r["AUF"]], "role": "extra", "markers": True}}
    charts = []
    for name, series, y_title, title in (
            ("efficiency", efficiency, "Efficiency (%)", "What if: efficiency against screen width"),
            ("auf", auf, "AUF (-)", "What if: AUF against screen width")):
        fig, data = line_chart(widths, series, x_title, y_title, title=title)
        show_chart(fig, data, key=key(f"chart_{name}"))
        charts.append(data)
    return charts


def class_table(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> pd.DataFrame:
    """One row per size class: sizes, c, flows and % passing (plain unit names)."""
    feed = streams["Feed"]
    size, rate = inp.unit("size_mm"), inp.unit("rate")
    table = pd.DataFrame({f"Mesh ({size})": inp.show(feed.grid.meshes / 1000.0, "size_mm"),
                          f"Representative size ({size})": inp.show(feed.grid.rep / 1000.0, "size_mm"),
                          "To oversize c (%)": 100.0 * r["c"]})
    for name, stream in streams.items():
        table[f"{name} ({rate})"] = inp.show(stream.class_tph, "rate")
    for name, stream in streams.items():
        table[f"{name} passing (%)"] = stream_passing(stream)
    return table


def stream_table(inp: Inputs, streams: dict[str, Stream]) -> pd.DataFrame:
    """Solids, water and % solids of the feed and both products."""
    rate = inp.unit("rate")
    return pd.DataFrame({
        "Stream": list(streams),
        f"Solids ({rate})": [inp.show(s.solids_tph, "rate") for s in streams.values()],
        f"Water ({rate})": [inp.show(s.water_tph, "rate") for s in streams.values()],
        "Solids by mass (%)": [s.percent_solids if s.solids_tph + s.water_tph > 0 else np.nan
                               for s in streams.values()]})


def result_rows(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[tuple]:
    """The screen's results in the units shown, for the table, the report and Excel."""
    rate, size = inp.unit("rate"), inp.unit("size_mm")
    return [("Oversize", inp.show(streams["Oversize"].solids_tph, "rate"), rate),
            ("Undersize", inp.show(streams["Undersize"].solids_tph, "rate"), rate),
            ("Efficiency", 100.0 * r["efficiency"], "%"), ("AUF", r["AUF"], ""),
            ("Cut size d50", inp.show(r["d50"], "size_mm"), size),
            ("Effective aperture hT", inp.show(r["hT"], "size_mm"), size),
            ("Open area", r["open_area"], "%"), ("Standard open area", r["open_area_standard"], "%"),
            ("A, basic capacity", inp.show(r["A"], "capacity"), inp.unit("capacity")),
            ("Q, fraction coarser than hT", r["Q"], ""), ("B", r["B"], ""),
            ("X, fraction finer than 0.5 hT", r["X"], ""), ("C", r["C"], ""), ("D", r["D"], ""),
            ("E", r["E"], ""), ("F", r["F"], ""), ("N, near-size fraction", r["N"], ""),
            ("Gc", r["Gc"], ""), ("K", r["K"], ""),
            ("Th", inp.show(r["Th"], "rate"), rate), ("P(h)", r["P(h)"], "")]


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings in the units shown, for the report and Excel."""
    rows = [("Feed source", st.session_state.get(page_key(FEED, "source"), ""), ""),
            ("Feed solids", inp.show(inp.feed.solids_tph, "rate"), inp.unit("rate")),
            ("Feed solids by mass", inp.feed.percent_solids, "%")]
    for name, value in (("aperture", inp.aperture_mm), ("wire", inp.wire_mm)):
        rows.append((FIELDS[name].label, inp.show(value, "size_mm"), inp.unit("size_mm")))
    rows.append(("Deck angle", inp.angle_deg, "deg"))
    for name, value in (("length", inp.length_m), ("width", inp.width_m)):
        rows.append((FIELDS[name].label, inp.show(value, "length"), inp.unit("length")))
    return rows + [("Bulk density", inp.show(inp.bulk_density, "density_kg_m3"),
                    inp.unit("density_kg_m3")),
                   ("Deck position", inp.deck, ""), ("Screening", "Wet" if inp.wet else "Dry", "")]


def equations(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[dict]:
    """Each step of the Karra model with its numbers, in the model's units."""
    w = streams["Feed"].solids_tph
    return [
        {"label": "Effective aperture (King Eq. 4.31)", "latex": TEX["ht"],
         "values": {"h": (inp.aperture_mm, "mm"), "dw": (inp.wire_mm, "mm"),
                    "θ": (inp.angle_deg, "deg"), "hT": (r["hT"], "mm")}},
        {"label": "Basic capacity A (King Sec. 4.2)", "latex": TEX["a"],
         "values": {"Open area": (r["open_area"], "%"),
                    "Standard open area": (r["open_area_standard"], "%"), "A": (r["A"], "t/h per m2")}},
        {"label": "Oversize factor B", "latex": TEX["b"], "values": {"Q": r["Q"], "B": r["B"]}},
        {"label": "Half-size factor C", "latex": TEX["c"], "values": {"X": r["X"], "C": r["C"]}},
        {"label": "Deck, wet screening and bulk density factors", "latex": TEX["def"],
         "values": {"S": inp.deck, "D": r["D"], "E": r["E"],
                    "Bulk density": (inp.bulk_density, "kg/m3"), "F": r["F"]}},
        {"label": "Near-size factor (King Eq. 4.40)", "latex": TEX["gc"],
         "values": {"P(1.25 hT)": r["P(1.25hT)"], "P(0.75 hT)": r["P(0.75hT)"], "N": r["N"],
                    "Gc": r["Gc"]}},
        {"label": "Load ratio K (King Eq. 4.42)", "latex": TEX["k"],
         "values": {"W, feed rate": (w, "t/h"), "P(hT)": r["P(hT)"], "Area": (r["area"], "m2"),
                    "K": r["K"]}},
        {"label": "Cut size (King Eq. 4.43)", "latex": TEX["d50"], "values": {"d50": (r["d50"], "mm")}},
        {"label": "Partition to oversize (King Eq. 4.41)", "latex": TEX["c_dp"],
         "values": {"c(d50)": float(partition(r["d50"], r["d50"]))}},
        {"label": "Capacity, efficiency and AUF (King Sec. 4.2)", "latex": TEX["auf"],
         "values": {"Th": (r["Th"], "t/h"), "U, undersize rate": (streams["Undersize"].solids_tph, "t/h"),
                    "P(h)": r["P(h)"], "Efficiency": (100.0 * r["efficiency"], "%"), "AUF": r["AUF"]}},
    ]


def cards(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any], widths: pd.DataFrame | None = None) -> None:
    """The five result cards; AUF turns amber above 1. Efficiency and AUF carry a sparkline of the
    what-if against screen width."""
    rate = inp.unit("rate")
    spark = {c: None if widths is None else [float(v) for v in widths[c].dropna()]
             for c in ("Efficiency (%)", "AUF (-)")}
    note = " The small line: the what-if against screen width (Charts tab)." if widths is not None else ""
    kpi_row([
        Kpi("Oversize", inp.show(streams["Oversize"].solids_tph, "rate"), rate,
            "Solids that stay on the screen."),
        Kpi("Undersize", inp.show(streams["Undersize"].solids_tph, "rate"), rate,
            "Solids that pass through the screen."),
        Kpi("Efficiency", fmt_pct(r["efficiency"]),
            help="Undersize rate / (feed rate × P(h)); P(h) = fraction of the feed finer than the "
                 "aperture." + note, sparkline=spark["Efficiency (%)"]),
        Kpi("Cut size d50", inp.show(r["d50"], "size_mm"), inp.unit("size_mm"),
            "d50 = hT·Gc/K^0.148 (King Eq. 4.43)."),
        Kpi("AUF", r["AUF"], help="AUF = feed rate × P(h) × efficiency / Th. Above 1 the screen is "
                                  "overloaded." + note, color="warning" if r["AUF"] > 1 else "",
            sparkline=spark["AUF (-)"]),
    ])
    example_badge(key("example"), CHECK_IDS)


def messages(r: dict[str, Any]) -> None:
    """Warnings: sizes below the feed data, and an overloaded screen."""
    for warning in r["warnings"]:
        st.warning(unit_symbol(warning), icon=":material/warning:")
    if r["AUF"] > 1:
        st.warning(f"AUF is {fmt(r['AUF'])}, above 1: the screen is overloaded.",
                   icon=":material/warning:")


def show_tables(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any],
                classes: pd.DataFrame, widths: pd.DataFrame) -> None:
    """Table tab: results, size classes, streams and the what-if widths."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in result_rows(inp, streams, r)}),
                 hide_index=True, width="content")
    st.markdown("**Size classes**")
    st.dataframe(fmt_table(classes.rename(columns=unit_symbol),
                           {c: "percent" for c in classes.columns if c.endswith("(%)")}),
                 hide_index=True, width="stretch")
    st.markdown("**Streams**")
    st.dataframe(fmt_table(stream_table(inp, streams).rename(columns=unit_symbol),
                           {"Solids by mass (%)": "percent"}), hide_index=True, width="stretch")
    st.markdown("**What if: screen width**")
    st.dataframe(fmt_table(widths.rename(columns=unit_symbol), {"Efficiency (%)": "percent"}),
                 hide_index=True, width="stretch", height=240)


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    if inp.feed is None:
        empty_state(":material/grid_on:", "No valid feed",
                    "Correct the feed data on the left, or press Load book example.")
        return
    start = time.perf_counter()
    try:
        oversize, undersize, r = inp.run()
        widths = what_if(inp)
    except ValueError as exc:
        show_error(exc)
        return
    streams = {"Feed": inp.feed, "Oversize": oversize, "Undersize": undersize}
    messages(r)
    cards(inp, streams, r, widths)
    tabs = result_tabs()
    with tabs.charts:
        charts = [partition_curve(inp, r), size_curves(inp, streams, is_book_feed(FEED, BOOK_FEED)),
                  factor_chart(inp, r), *what_if_charts(inp, r, widths)]
    classes = class_table(inp, streams, r)
    with tabs.table:
        show_tables(inp, streams, r, classes, widths)
    with tabs.equations:
        show_equations(equations(inp, streams, r))
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    tables = {"Size classes": classes, "Streams": stream_table(inp, streams), "What if width": widths}
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(inp, streams, r), tables=tables,
                 charts=charts, check_ids=CHECK_IDS, equations=equations(inp, streams, r),
                 sheets=tables, purpose=PURPOSE)
    status_footer("Karra vibrating screen", KING_REF, seconds,
                  "imperial units" if inp.imperial else "metric units")


page_header(TITLE, PURPOSE, KING_REF,
            "Classification", ":material/grid_on:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
