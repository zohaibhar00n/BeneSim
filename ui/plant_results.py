"""The plant dashboard of the Flowsheet studio, shared by the Templates and Builder tabs: the
results tabs Overview | Diagram | Sankey | Streams | Water balance | Convergence (then
Equations, Model notes and Book check), the stream inspector and the Sankey diagram.
The numbers come from models/plant.py (King (2012) Sec. 10.3)."""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from models.flowsheet import Flowsheet, FlowsheetResult, p80_um
from models.mineral_tracking import fresh_feed_tph, mineral_balance, mineral_table
from models.plant import (ASSAY_BASIS, WATER_COLUMN, assay_names, convergence_frames, plant_kpis, sankey_bases,
                          sankey_data, stream_summary, water_balance)
from models.stream import Stream
from models.validity import Finding, solids_volume_fraction
from ui import motion
from ui.charts import bar_chart, sankey_chart, select_chart, show_chart, size_curve_chart
from ui.circuit import history_chart, passes_table
from ui.diagrams import SIZE_UNITS, Point, Routes, convergence_animation, flowsheet_diagram
from ui.equations import show_equations
from ui.export import excel_download
from ui.format import fmt, fmt_balance_error, fmt_pct, fmt_table, unit_symbol
from ui.inputs import store_feed
from ui.layout import Kpi, check_panel, empty_state, kpi_grid, kpi_row, validity_messages
from ui.report import add_to_report_button, make_report_item
from ui.state import page_key

TAB_LABELS: tuple[str, ...] = (
    ":material/dashboard: Overview", ":material/account_tree: Diagram", ":material/waterfall_chart: Sankey",
    ":material/table: Streams", ":material/water_drop: Water balance", ":material/trending_down: Convergence",
    ":material/function: Equations", ":material/description: Model notes", ":material/verified: Book check",
)
MAX_CARDS = 5


@dataclass(frozen=True)
class PlantView:
    """A solved plant as the dashboard shows it.

    page: widget-key prefix of the tab ("flowsheet" or "flowsheet_builder"); title and
    king_ref: for report items; positions and routes: the drawing; size_unit: "um" or "mm";
    product: the product of the cards (None = all products together); recycles: the streams
    of the circulating load (empty = the tear streams); assay (e.g. "Cu_pct") and
    assay_label (e.g. "Cu"): grade and recovery of the product.
    """

    page: str
    title: str
    king_ref: str
    plant: Flowsheet
    result: FlowsheetResult
    positions: Mapping[str, Point]
    routes: Routes | None
    size_unit: str
    diagram_title: str
    product: str | None = None
    recycles: tuple[str, ...] = ()
    assay: str = ""
    assay_label: str = ""
    minerals: tuple[str, ...] = ()
    minerals_gpt: tuple[str, ...] = ()

    def key(self, name: str) -> str:
        """Widget key on this tab."""
        return page_key(self.page, name)


class PlantTabs(NamedTuple):
    """The results tabs of the plant dashboard."""

    overview: DeltaGenerator
    diagram: DeltaGenerator
    sankey: DeltaGenerator
    streams: DeltaGenerator
    water: DeltaGenerator
    convergence: DeltaGenerator
    equations: DeltaGenerator
    notes: DeltaGenerator
    check: DeltaGenerator


def kpis(view: PlantView) -> dict[str, Any]:
    """plant_kpis of the view, with grade and recovery when it has an assay and a product."""
    product = view.product if view.assay else None
    return plant_kpis(view.plant, view.result, view.assay or None, product)


# ---- Overview --------------------------------------------------------------------------------


def headline(view: PlantView) -> dict[str, float]:
    """Product solids (t/h), recycle solids (t/h), load_pct (the circulating load of the view's
    recycles, %), product P80 (um) and the plant KPIs (plant_kpis)."""
    r = view.result
    names = [view.product] if view.product else r.products
    recycles = list(view.recycles) or r.tears
    fresh = sum(r.streams[n].solids_tph for n in r.feeds)
    recycle = sum(r.streams[n].solids_tph for n in recycles)
    return {"product_tph": sum(r.streams[n].solids_tph for n in names), "recycle_tph": recycle,
            "load_pct": 100.0 * recycle / fresh if fresh > 0 else math.nan,
            "product_p80_um": p80_um(r.streams[view.product]) if view.product else math.nan, **kpis(view)}


def overview_cards(view: PlantView, values: Mapping[str, Any]) -> None:
    """Product, circulating load, product P80 (when there is room), specific energy (when a unit
    reports power), grade and recovery (when there is an assay) and the balance error."""
    product = view.product or "products"
    cards = [Kpi("Concentrate" if view.assay else "Product" if view.product else "Products", values["product_tph"],
                 "t/h", f"Solids in the {product}."),
             Kpi("Circulating load", fmt_pct(values["load_pct"] / 100.0),
                 help=f"Solids in the {', '.join(view.recycles) or 'tear streams'} over the fresh feed solids.")]
    if not math.isnan(values["specific_energy_kwh_t"]):
        cards.append(Kpi("Specific energy", values["specific_energy_kwh_t"], "kWh/t",
                         "Net power of the mills over the fresh feed solids."))
    if "grade_pct" in values:
        cards += [Kpi(f"{view.assay_label} grade", values["grade_pct"], "%", f"{view.assay_label} assay of the {product}."),
                  Kpi(f"{view.assay_label} recovery", fmt_pct(values["recovery_pct"] / 100.0),
                      help=f"Share of the {view.assay_label} in the fresh feed that reaches the {product}.")]
    if len(cards) < MAX_CARDS - 1 and not math.isnan(values["product_p80_um"]):
        cards.insert(2, Kpi("Product P80", values["product_p80_um"] / SIZE_UNITS[view.size_unit], view.size_unit,
                            "Size that 80 % of the product passes."))
    cards.append(Kpi("Balance error", fmt_balance_error(values["balance_error"]),
                     help="Largest imbalance of feeds, water added, size change and products, over the flow in."))
    kpi_row(cards[:MAX_CARDS], key=view.page)  # the Templates and Builder tabs both show these cards


def products_table(view: PlantView) -> pd.DataFrame:
    """One row per plant product: solids, water, % solids, share of the fresh feed, P80 and assays."""
    r = view.result
    fresh = sum(r.streams[n].solids_tph for n in r.feeds)
    rows = []
    for name in r.products:
        s = stream_summary(r.streams[name])
        rows.append({"Product": name, "Solids (t/h)": s["solids_tph"], "Water (t/h)": s["water_tph"],
                     "Solids (%)": s["percent_solids"],
                     "Share of the fresh feed (%)": 100.0 * s["solids_tph"] / fresh if fresh > 0 else math.nan,
                     f"P80 ({view.size_unit})": s["d80_um"] / SIZE_UNITS[view.size_unit],
                     **{f"{p} (%)": v for p, v in s["assays"].items()}})
    return pd.DataFrame(rows)


def kpi_rows(view: PlantView, values: Mapping[str, Any]) -> list[tuple[str, Any, str]]:
    """The plant KPIs as (name, value, unit) rows."""
    rows = [("Fresh feed", values["fresh_feed_tph"], "t/h")]
    rows += [(f"Product '{n}'", v, "t/h") for n, v in values["products_tph"].items()]
    rows += [(f"Circulating load of tear stream '{n}'", v, "%") for n, v in values["circulating_load_pct"].items()]
    rows += [("Water added", values["water_added_tph"], "t/h"), ("Net power", values["power_kw"], "kW"),
             ("Specific energy", values["specific_energy_kwh_t"], "kWh/t")]
    if "grade_pct" in values:
        rows += [(f"Product {view.assay_label} grade", values["grade_pct"], "%"),
                 (f"{view.assay_label} recovery", values["recovery_pct"], "%")]
    return rows + [("Balance error", values["balance_error"], "")]


def show_table(table: pd.DataFrame, percent: Sequence[str] = ()) -> None:
    """A table with numbers through ui/format.py and unit symbols in the headers."""
    shown = table.rename(columns=unit_symbol)
    formats = {c: "percent" for c in shown.columns if c.endswith("(%)") or c in percent}
    st.dataframe(fmt_table(shown, formats), hide_index=True, width="stretch")


def overview_tab(view: PlantView, values: Mapping[str, Any], units: pd.DataFrame,
                 extra: Callable[[], list[dict]], findings: Sequence[Finding] = ()) -> list[dict]:
    """Cards, the validity findings, the products table, the plant KPIs and the units' results,
    then `extra` (the page's own charts, e.g. the what-if); returns the charts `extra` drew."""
    overview_cards(view, values)
    validity_messages(findings)
    st.markdown("**Products**")
    show_table(products_table(view))
    with st.expander("Plant KPIs and unit results", icon=":material/table:"):
        rows = kpi_rows(view, values)
        st.dataframe(fmt_table(pd.DataFrame({"Quantity": [r[0] for r in rows], "Value": [r[1] for r in rows],
                                             "Unit": [unit_symbol(r[2]) for r in rows]})),
                     hide_index=True, width="stretch")
        if not units.empty:
            show_table(units)
    return extra()


# ---- Diagram and stream inspector ------------------------------------------------------------


Choice = tuple[str, str]  # ("stream", name) or ("unit", name)


def choices(view: PlantView) -> list[Choice]:
    """Every stream, then every unit (whose feed the inspector shows)."""
    return [("stream", n) for n in view.result.streams] + [("unit", u) for u in view.plant.units]


def apply_selection(view: PlantView, points: Sequence[Mapping[str, Any]]) -> None:
    """Open a newly clicked stream or unit in the inspector (a selection already shown is ignored,
    so the selectbox stays free to choose)."""
    picked = next((tuple(p["customdata"]) for p in points if len(p.get("customdata") or []) == 2), None)
    last = st.session_state.get(view.key("clicked"))
    if picked and picked != last and picked in choices(view):
        st.session_state[view.key("inspect")] = picked
    st.session_state[view.key("clicked")] = picked


def inspector_choice(view: PlantView) -> Choice:
    """The selectbox of every stream and unit; starts on the first product."""
    options = choices(view)
    if st.session_state.get(view.key("inspect")) not in options:
        st.session_state[view.key("inspect")] = ("stream", (view.product or view.result.products[0]))
    return st.selectbox("Stream to inspect", options, key=view.key("inspect"),
                        format_func=lambda c: c[1] if c[0] == "stream" else f"Unit {c[1]} (its feed)",
                        help="Click a stream or a unit in the diagram, or choose it here.")


def summary_cards(stream: Stream, size_unit: str, key: str | None = None) -> None:
    """The stream summary as cards, up to four to a row (`key` names the row)."""
    s = stream_summary(stream)
    size = SIZE_UNITS[size_unit]
    kpi_grid([Kpi("Solids", s["solids_tph"], "t/h"), Kpi("Water", s["water_tph"], "t/h"),
              Kpi("Pulp", s["pulp_tph"], "t/h"), Kpi("Solids by mass", fmt_pct(s["percent_solids"] / 100.0)),
              Kpi("Pulp density", s["pulp_density_t_m3"], "t/m3"), Kpi("Volume flow", s["volume_m3_h"], "m3/h"),
              Kpi("D50", s["d50_um"] / size, size_unit), Kpi("D80", s["d80_um"] / size, size_unit)],
             columns=4, key=key)


def stream_size_chart(view: PlantView, name: str, stream: Stream) -> dict | None:
    """The size distribution of the inspected stream (none without solids or with one class)."""
    if stream.grid.n < 2 or not stream.solids_tph > 0:
        empty_state(":material/ssid_chart:", "No size distribution", "This stream has one size class or no solids.")
        return None
    fig, data = size_curve_chart({name: {"x": stream.grid.meshes / SIZE_UNITS[view.size_unit], "y": stream.passing,
                                         "role": "product1"}},
                                 title=f"Size distribution of {name}", x_title=f"Particle size ({view.size_unit})")
    show_chart(fig, data, key=view.key("chart_inspect"))
    return data


def type_table(stream: Stream) -> pd.DataFrame:
    """Particle types with their solids, share and assays."""
    return stream.to_table()[1]


def inspector_item(view: PlantView, name: str, stream: Stream, chart: dict | None) -> dict[str, Any]:
    """The report item of the inspected stream."""
    s = stream_summary(stream)
    size = SIZE_UNITS[view.size_unit]
    results = [("Solids", s["solids_tph"], "t/h"), ("Water", s["water_tph"], "t/h"), ("Pulp", s["pulp_tph"], "t/h"),
               ("Solids by mass", s["percent_solids"], "%"), ("Pulp density", s["pulp_density_t_m3"], "t/m3"),
               ("Volume flow", s["volume_m3_h"], "m3/h"), ("D50", s["d50_um"] / size, view.size_unit),
               ("D80", s["d80_um"] / size, view.size_unit), *((f"Assay {p}", v, "%") for p, v in s["assays"].items())]
    by_size, by_type = stream.to_table()
    return make_report_item(view.page, f"Stream {name} ({view.title})", view.king_ref, [("Stream", name, "")],
                            results, tables={"Size distribution": by_size, "Particle types": by_type},
                            charts=[chart] if chart else [],
                            purpose=f"The stream {name} of the solved flowsheet in detail")


def stream_inspector(view: PlantView, choice: Choice) -> None:
    """Summary cards, size chart, particle-type and assay table, and the two actions."""
    kind, name = choice
    stream = view.result.streams[name] if kind == "stream" else view.result.unit_feeds[name]
    label = name if kind == "stream" else f"Feed of {name}"
    st.markdown(f"**{label}**")
    summary_cards(stream, view.size_unit, key=view.page)
    chart = stream_size_chart(view, label, stream)
    show_table(type_table(stream))
    if kind == "unit":
        numbers = {k: v for k, v in view.result.unit_results[name].items()
                   if isinstance(v, (int, float, np.number)) and not isinstance(v, bool)}
        if numbers:
            st.dataframe(fmt_table(pd.DataFrame({"Result": list(numbers), "Value": list(numbers.values())})),
                         hide_index=True, width="stretch")
    with st.container(horizontal=True, gap="small"):
        st.button("Use as feed in other tools", key=view.key("use_feed"), icon=":material/input:",
                  on_click=store_feed, args=(stream, f"{view.title}: {label}"),
                  disabled=not stream.solids_tph > 0, help="Store this stream as the feed other tools can load.")
        add_to_report_button(inspector_item(view, label, stream, chart), key=view.key("add_stream"))


def diagram_tab(view: PlantView) -> dict:
    """The diagram with clickable streams and units over the full width, the stream inspector
    under it; returns the diagram's data."""
    fig, data = flowsheet_diagram(view.plant, view.result, view.positions, view.size_unit, view.diagram_title,
                                  view.routes)
    apply_selection(view, select_chart(fig, data, view.key("chart_diagram")))
    st.caption("Click a stream or a unit to inspect it below. Dashed arrows are tear streams; amber arrows are "
               "recycles.")
    with st.container(border=True, key=f"card-{view.page}-inspector"):
        st.subheader(":material/search: Stream inspector", anchor=False)
        stream_inspector(view, inspector_choice(view))
    return data


# ---- Sankey, streams, water and convergence -------------------------------------------------


def basis_label(basis: str) -> str:
    """Solids, Water, or the assay's component, e.g. "Cu (assay Cu_pct)"."""
    if basis.startswith(ASSAY_BASIS):
        prop = basis[len(ASSAY_BASIS):]
        return f"{prop.removesuffix('_pct')} (assay {prop})"
    return basis.capitalize()


def sankey_tab(view: PlantView) -> None:
    """The Sankey diagram on the chosen basis."""
    bases = sankey_bases(view.result)
    if st.session_state.get(view.key("basis")) not in bases:
        st.session_state[view.key("basis")] = bases[0]
    basis = st.segmented_control("Basis", bases, key=view.key("basis"), format_func=basis_label,
                                 help="Solids, water, or the t/h of a component (solids × assay / 100).") or bases[0]
    data = sankey_data(view.plant, view.result, basis)
    if not any(l["value"] > 0 for l in data["links"]):
        empty_state(":material/water:", "Nothing to draw",
                    f"No stream of this plant carries {basis_label(basis).lower()}.")
        return
    fig, chart = sankey_chart(data, f"Sankey diagram: {basis_label(basis).lower()} flows (t/h)",
                              order=view.result.order)
    show_chart(fig, chart, key=view.key("chart_sankey"))
    st.caption("Feeds slate, units teal, products blue, water added light blue; recycle streams amber.")


def streams_frame(view: PlantView) -> pd.DataFrame:
    """Every stream (rows) with its summary (columns), sizes in the view's size unit."""
    size, unit = SIZE_UNITS[view.size_unit], view.size_unit
    rows = []
    for name, stream in view.result.streams.items():
        s = stream_summary(stream)
        rows.append({"Stream": name, "Solids (t/h)": s["solids_tph"], "Water (t/h)": s["water_tph"],
                     "Pulp (t/h)": s["pulp_tph"], "Solids (%)": s["percent_solids"],
                     "Solids (% by volume)": 100.0 * solids_volume_fraction(stream) if s["pulp_tph"] else math.nan,
                     "Pulp density (t/m3)": s["pulp_density_t_m3"], "Volume flow (m3/h)": s["volume_m3_h"],
                     f"D50 ({unit})": s["d50_um"] / size, f"D80 ({unit})": s["d80_um"] / size,
                     **{f"{p} (%)": v for p, v in s["assays"].items()}})
    return pd.DataFrame(rows)


STREAM_HELP = {"Solids (%)": "Solids by mass of the pulp.",
               "Solids (% by volume)": "Solids volume over pulp volume (water 1 t/m³).",
               "Pulp density (t/m3)": "Mass of pulp per volume.",
               "Volume flow (m3/h)": "Pulp volume flow: solids volume plus water.",
               "D50": "Size that 50 % of the solids pass.", "D80": "Size that 80 % of the solids pass."}


GPT_BELOW = 1e-4  # minerals under 0.01 % of the fresh feed (100 g/t) start in g/t


def mineral_choice(view: PlantView) -> tuple[list[str], list[str]]:
    """The minerals to track and those shown in g/t, chosen by the user (the view's minerals,
    or every particle type, to start with)."""
    names = list(view.result.streams[view.result.feeds[0]].type_names)
    feed = fresh_feed_tph(view.result)
    start = [m for m in view.minerals if m in names] or names
    small = list(view.minerals_gpt) or [n for n, t in zip(names, feed) if feed.sum() > 0 and t / feed.sum() < GPT_BELOW]
    chosen = st.multiselect("Minerals to track", names, default=start, key=view.key("minerals"),
                            help="Particle types whose flow, grade and recovery are followed through every stream.")
    gpt = st.multiselect("Grades in g/t", names, default=[n for n in small if n in names], key=view.key("minerals_gpt"),
                         help="Minerals whose grade is shown in grams per tonne instead of %, e.g. gold.")
    return chosen, gpt


def mineral_section(view: PlantView) -> dict[str, pd.DataFrame]:
    """Mineral tracking when the plant carries several particle types: the chosen minerals' t/h,
    grade and recovery in every stream, and their balance around every unit. Returns the tables
    for the Excel download."""
    if len(view.result.streams[view.result.feeds[0]].types) < 2:
        return {}
    with st.expander("Mineral tracking", expanded=True, icon=":material/diamond:"):
        chosen, gpt = mineral_choice(view)
        if not chosen:
            st.info("Choose at least one mineral to track.")
            return {}
        table = mineral_table(view.plant, view.result, chosen, [m for m in gpt if m in chosen])
        show_table(table)
        st.caption("Grade: the mineral's share of the stream's solids. Recovery: its flow over its flow in the "
                   "fresh feed. Mass pull: the stream's solids over the fresh feed solids.")
        balance = mineral_balance(view.plant, view.result, chosen)
        st.markdown("**Balance of each mineral around each unit**")
        show_table(balance)
    return {"Minerals": table, "Mineral balance": balance}


def streams_tab(view: PlantView) -> None:
    """The stream table with units and formats, mineral tracking, and their Excel download."""
    table = streams_frame(view)
    columns = {c: st.column_config.NumberColumn(unit_symbol(c), help=STREAM_HELP.get(c, STREAM_HELP.get(c.split(" (")[0])))
               for c in table.columns if c != "Stream"}
    percent = {c: "percent" for c in table.columns if c.endswith("(%)") or c.endswith("by volume)")}
    st.dataframe(fmt_table(table, percent), hide_index=True,
                 width="stretch", column_config={"Stream": st.column_config.TextColumn("Stream", pinned=True),
                                                 **columns})
    minerals = mineral_section(view)
    excel_download({"Streams": table, **minerals}, f"BeneSim_{view.page}_streams", f"{view.title}: streams",
                   key=view.key("streams_excel"))


def water_tab(view: PlantView) -> dict:
    """The water balance table and a bar chart of water in against water out."""
    table = water_balance(view.result)
    show_table(table)
    totals = table.set_index("Item")[WATER_COLUMN]
    fig, data = bar_chart(["Water in", "Water out"], {"Water (t/h)": {"y": [totals["Water in"], totals["Water out"]],
                                                                     "role": "product3"}},
                          "Water balance: water in against water out", "Plant water", "Water (t/h)")
    show_chart(fig, data, key=view.key("chart_water"))
    return data


def replay_convergence(view: PlantView) -> None:
    """Animated chart on request: the diagram's stream labels and the circulating load pass by pass
    (up to 40 passes)."""
    frames = convergence_frames(view.result)
    if len(frames) < 2 or not st.toggle("Replay convergence", key=view.key("replay"),
                                        help="The diagram as the passes of the solution went, up to 40 passes."):
        return
    fig, data = convergence_animation(view.plant, view.result, view.positions, frames, view.diagram_title,
                                      view.routes)
    show_chart(fig, data, key=view.key("chart_replay"))
    st.caption("Press Replay: the stream labels show solids and % solids after each pass; the title gives the "
               "circulating load of the tear streams.")


def convergence_tab(view: PlantView) -> dict:
    """The change of each pass (log axis), the passes and the tear streams; with Animations on, the
    convergence replay."""
    data = history_chart(view.result, view.key("chart_history"))
    st.caption(f"{view.result.passes} passes; tear streams: {', '.join(view.result.tears) or 'none'}.")
    if motion.enabled():
        replay_convergence(view)
    show_table(passes_table(view.result))
    return data


def plant_tabs() -> PlantTabs:
    """The results tabs."""
    return PlantTabs(*st.tabs(list(TAB_LABELS)))


def show_plant_results(view: PlantView, units: pd.DataFrame, extra: Callable[[], list[dict]],
                       equations: list[dict], notes: str, check_ids: list[str],
                       findings: Sequence[Finding] = ()) -> dict[str, Any]:
    """The whole results area, with the validity `findings` in the Overview; returns the charts
    drawn ("diagram", "history", "water" and the list "extra") and the headline values ("values")."""
    values = headline(view)
    tabs = plant_tabs()
    with tabs.overview:
        extra_charts = overview_tab(view, values, units, extra, findings)
    with tabs.diagram:
        diagram = diagram_tab(view)
    with tabs.sankey:
        sankey_tab(view)
    with tabs.streams:
        streams_tab(view)
    with tabs.water:
        water = water_tab(view)
    with tabs.convergence:
        history = convergence_tab(view)
    with tabs.equations:
        show_equations(equations)
    with tabs.notes:
        st.markdown(notes)
    with tabs.check:
        check_panel(check_ids)
    return {"diagram": diagram, "history": history, "water": water, "extra": extra_charts, "values": values}


def first_assay(result: FlowsheetResult) -> str:
    """The first assay the feeds carry ("" for none)."""
    names = assay_names(result.streams[result.feeds[0]])
    return names[0] if names else ""
