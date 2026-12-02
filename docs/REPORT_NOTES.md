# BeneSim - notes for the written CEP report

> **REWRITE THIS IN YOUR OWN WORDS BEFORE YOU SUBMIT IT.**
> These are working notes: the facts, equation numbers and numbers you need for the report, collected
> from the program. They are not report text. Your report must be your own writing; check every
> equation number against your copy of King (2012) before you cite it.

Reference for every model: King, R.P. (2012). *Modeling and Simulation of Mineral Processing Systems*,
2nd ed. Society for Mining, Metallurgy, and Exploration (SME), Englewood, Colorado.

---

## 1. Problem statement and objectives

**Problem.** Mineral processing plants are designed and optimised with simulators that predict how each
unit (screen, cyclone, crusher, mill, separator, thickener) and the whole circuit respond to the feed and
the settings. Commercial simulators are expensive and closed: a student cannot see the equations behind a
number. King (2012) gives the models with worked examples, but working them by hand is slow and invites
arithmetic slips, and the printed book has slips of its own.

**Aim.** Build an open, offline simulator, BeneSim, that implements the unit models of King (2012), solves
whole circuits with recycle streams, and shows for every result the equation used and its check against
the book's worked example.

**Objectives.**
1. Implement the King models of particle size, liberation, settling, classification (screens,
   hydrocyclones), comminution (crushers, mills), dense-medium separation, jigs, magnetic separation,
   flotation (cells, bubbles, froth) and dewatering (thickeners, filters), each citing its equation numbers.
2. Solve plant flowsheets with recycles by the sequential modular method of King Sec. 10.3.
3. Reconcile plant survey data by least squares and calibrate the hydrocyclone model on a survey
   (King Sec. 10.2: models only show trends until calibrated).
4. Verify every model against the worked examples of the book, and record where the book itself is wrong.
5. Give a professional interface (one layout for every tool, units on every input, charts with units),
   project files, case comparison, sensitivity studies and a Word report in the UET CEP format.

---

## 2. Software design

### 2.1 Layers
BeneSim is written in Python and runs as a Streamlit web app on the user's own computer (no internet).
The code is split into layers that only call downwards:

| Layer | Folder | What it does | May use |
|---|---|---|---|
| Models | `models/` | The engineering: King's equations, the Stream, the flowsheet solver, mass balancing, book checks | numpy, scipy, pandas, networkx; never Streamlit or Plotly |
| Reports | `reports/` | Word report in the UET format, Excel workbook, figures redrawn with matplotlib | python-docx, matplotlib, openpyxl; never Streamlit |
| Interface parts | `ui/` | The design system: page layout, theme colours, number formatting, charts, inputs, diagrams | Streamlit, Plotly |
| Pages | `app_pages/` | One file per page: read inputs, call the models, show the results; no formulas | the layers above |
| Entry | `app.py`, `ui/registry.py` | Navigation and Home cards, built from one list of pages | |

Because the models never import Streamlit, every model is tested on its own with pytest, and the same
models serve the pages, the flowsheet solver, the sensitivity studio and the report.

### 2.2 Folders
```
app.py              start of the app (navigation, sidebar)
app_pages/          one file per page (22 pages)
models/             engineering models, one file per subject; checks.py = book checks
reports/            Word (UET format) and Excel reports, report figures
ui/                 layout, theme, format, charts, inputs, diagrams, registry of pages
data/               book tables as CSV; demo project and demo survey
assets/             logos
tests/              one test file per model file, page tests, demo-project and notes scripts
docs/               user guide, these notes, progress log, questions, gates, demo script
```

### 2.3 The Stream
A Stream carries the solids flow (t/h) by **size class and particle type**, plus the water flow (t/h).
Size classes run from coarse to fine; class i lies between mesh i and mesh i+1 and the last class is
everything finer than the smallest mesh. A unit that acts on size only (screen, crusher, mill) applies the
same split or size change to every particle type; a separator by density, grade or susceptibility acts on
the particle types.

### 2.4 Design system
- **One page layout** (`ui/layout.py`): header; settings panel on the left (about a third of the width,
  starting with "Load book example", inputs grouped in Feed, Equipment, Operating conditions, Model);
  results on the right: 3 to 5 result cards with units, tabs Charts, Table, Equations, Model notes,
  Book check; actions Add to report, Save case, Download Excel; status line with the model, its King
  section and the calculation time.
- **Colours** only from `ui/theme.py`; fixed stream colours: feed slate, first product teal, second
  product amber, third product blue, extra series violet; recycle streams amber and dashed.
- **Numbers** through `ui/format.py`: 4 significant figures, thousands separators, percentages with one
  decimal; units with proper symbols (µm, m³/h, °).
- **Charts** through `ui/charts.py`: title, axis titles with units, legend at the top, log axes for sizes,
  light and dark mode.
- **Messages**: red for bad input (one plain sentence, details folded away), amber for model validity
  limits, blue for notes; never a traceback.
- **Speed**: pages update live when a calculation takes under about half a second; slower work (whole
  flowsheets, two-way maps, the report) runs on a Run button with a progress box, and results are cached.

### 2.5 Quality
- Every function that implements a book equation cites it in its docstring with the units of its
  arguments; Home counts the distinct equation numbers cited in `models/` (154).
- Bad input raises a ValueError with a plain message that names the input and its range.
- 1,110+ automated tests (pytest), including a smoke test of every page with its book example loaded
  (Streamlit AppTest) and the full book-check table.
- Book checks are registered in `models/checks.py` and shown on the Book checks page.

---

## 3. The tools and their King models

Each tool below lists the King models with equation numbers, the assumptions and the book example.

### 3.1 Size analysis (King Ch. 2)
- Rosin-Rammler (Eq. 2.2), log-normal (Eq. 2.3-2.5), logistic (Eq. 2.6), Gates-Gaudin-Schuhmann (Eq. 2.13);
  representative size of a class = √(upper × lower) (Eq. 2.45).
- Fitting: a straight line in each model's linear coordinates gives the start; least squares on the
  fraction passing refines it; models ranked by the sum of squared errors.
- D50 and D80 from the data by monotone (PCHIP) interpolation against ln(size), not from a fitted model.
- Example: King Table 2.1 (the book prints the data only; check T-2.1 is a reference value).

### 3.2 Liberation (King Ch. 3)
- Beta liberation distribution (Sec. 3.1, Eq. 3.1-3.11) in 12 grade classes; mean grade from the class
  midpoints (Eq. 3.12) or by Simpson's rule (Eq. 3.13).
- Andrews-Mika diagram (Sec. 3.4, Eq. 3.32-3.36) and the progeny grade distribution (Eq. 3.37-3.41).
- Assumption: BeneSim's default a = χ1γ, b = (1 − χ1)γ keeps the mean progeny grade equal to the parent
  grade; the Example 3.2 form (a = g1γ, b = (1 − g1)γ) is a switch.
- Examples: King Table 3.1 / Example 3.1 (mean grade 0.285, check EX-3.1) and Example 3.2 (gu 1.158 at
  53 µm, check EX-3.2).

### 3.3 Settling velocity (King Sec. 4.5)
- Dimensionless size dp* (Eq. 4.100) and velocity VT* (Eq. 4.101); drag curves of Abraham (Eq. 4.89) and
  Turton-Levenspiel (Eq. 4.90); Karamanev (Eq. 4.93) for velocity from size; Eq. 4.94 for size from
  velocity; Concha-Almendra (Eq. 4.108-4.109); Stokes' law (Eq. 4.113, valid for Rep < 1);
  non-spherical particles by Concha-Barrientos (Eq. 4.114-4.134).
- Assumption: Eq. 4.93 uses the Archimedes number Ar = 0.75Φ1 (see Section 6).
- Examples: King Examples 4.1-4.4 (checks EX-4.1 to EX-4.4).

### 3.4 Vibrating screen (King Sec. 4.2)
- Karra model, Eq. 4.30-4.48: effective aperture hT = (h + dw)cos θ − dw (Eq. 4.31); capacity factors A
  to G; near-size factor (Eq. 4.40); cut size d50 = hT·Gc/K^0.148 (Eq. 4.43); partition
  c = 1 − exp(−0.693(dp/d50)^5.9) (Eq. 4.41); AUF above 1 = overloaded.
- Assumptions: woven-wire cloth; every particle type of a size class splits alike; wet screening sends all
  water to the undersize.
- Example: King Example 10.1, 99.4 short t/h on a 16 ft × 0.8 ft screen: oversize 31.17 short t/h
  (check EX-10.1, Pass).

### 3.5 Hydrocyclone (King Sec. 4.6)
- Partition curves (Eq. 4.146-4.160): Rosin-Rammler, logistic, exponential sum; actual curve
  c = α + (1 − α)e(x), x = dp/d50c; density effect on d50c (Eq. 4.145).
- Plitt model (Eq. 4.161-4.172) with calibration factors kS, kD, kL; several particle types
  (Eq. 4.175-4.176). Eq. 4.170 is not used (it disagrees with Eq. 4.155 and 4.169).
- Assumptions: the ore density of Example 10.2 is not in the book; 3,500 kg/m³ is assumed. The book's
  rounded constants 0.693, 1.572, 2.1972 are replaced by ln 2, 1.5725, 2 ln 3.
- Examples: magnetite d50c (check EX-4.5, Pass); King Example 10.2 underflow (check EX-10.2, differs by
  1.4 %, explained by the assumed density).
- Feed head from the flow (Prompt 26): Plitt's pressure equation, section 3.16; validity limits, section 3.17.

### 3.16 The Plitt pressure equation: feed head from the flow (Prompt 26)
King's model takes the feed head H as an input (3.81 m in Example 10.2), so in a closed circuit the head stays
fixed while the flow changes: diluting the cyclone feed from 66.9 to 58 % solids sends 2.4 times the flow through
the same cyclones at the same head. Plitt's pressure equation links flow and head.
- **Source:** L.R. Plitt, "A mathematical model of the hydrocyclone classifier", CIM Bulletin 69(776), 1976, as
  given on the SysCAD help page "Cyclone" (Plitt pressure drop). Whether King Sec. 4.4 prints it is still to be
  checked in the book (docs/P26_FOR_ME.md).
- **Equation (original units):** ΔP = kP · 1.88 Q^1.78 exp(0.0055 Cv) / (Dc^0.37 Di^0.94 h^0.28 (Du² + Do²)^0.87),
  ΔP in kPa, Q in L/min per cyclone, Dc, Di, Do, Du and h in cm, Cv the feed solids in % by volume; free discharge
  of both products. Head H = ΔP/(ρpulp g) in m of slurry (ρpulp in t/m³, g = 9.81 m/s²). kP is a calibration
  factor (default 1.0), like kS, kD and kL; kP = measured head / head with kP = 1.
- **Units check:** Plitt's water-split constant 1.9 in these units becomes King's 3.79 in SI units
  (1.9 × (10⁴)^0.36 × 100^0.54 / 100^1.11 = 3.791). Written in SI units (Q in m³/s, sizes in m, exp(0.55 φ)) the
  pressure equation has the constant 131.60; both forms agree to 1e-9.
- **Example 10.2 feed:** Q 108.74 m³/h per cyclone, φ 0.3661, ΔP 80.52 kPa, ρpulp 1.9152 t/m³, H 4.286 m; a
  measured 3.81 m gives kP 0.8890.
- **Grinding circuit, head from the flow (kP 1):** circulating load 225.9 % (238.5 % with the fixed head),
  underflow 89.65 % solids by mass = 71.22 % by volume, product P80 392.2 µm, water added 179.8 t/h, head 6.581 m.
  With the fixed head every existing number is unchanged (all 40 checks equal).

### 3.17 Physical validity limits (Prompt 26)
The models are empirical fits; they give an answer even where a real plant could not run. Plitt's water split
has no spigot-capacity limit, so the model can send more solids to the spigot than can flow out of it; a real
cyclone ropes long before that. BeneSim checks every cyclone underflow (solids volume fraction = solids volume /
pulp volume, water 1 t/m³), every circulating load and every fixed head, and says so with its basis:

| Limit | Value | Level and message | Basis |
|---|---|---|---|
| UF_WARN | 0.55 solids by volume | warning: Dense underflow: roping is likely | engineering judgement - adjustable (set it from a roping criterion you can cite or from plant data) |
| UF_LIMIT | 0.64 solids by volume | error: Underflow denser than a random packing of equal spheres: outside the range where the cyclone model can be trusted; a real cyclone would rope | physics: random close packing of equal spheres is about 0.64 by volume (a wide size distribution packs somewhat denser, so this is a plausibility limit, not an impossibility) |
| CL_WARN | 400 % circulating load | warning: Very high circulating load: check mill and pump capacity | engineering judgement - adjustable |
| HEAD_TOL | 25 % | info: the head Plitt's pressure equation needs (kP = 1) differs from the fixed head | published equation (Plitt 1976) |

One finding per quantity, the highest level that applies. The default grinding circuit makes an underflow of
87.5 % solids by mass = 66.7 % by volume (ore 3.5 t/m³): one error; its circulating load of 238.5 % is fine; Plitt
needs 7.04 m of head against the fixed 3.81 m (+85 %). A spigot of 85 mm gives 57.2 % (warning), 90 mm 53.5 %
(no finding), 100 mm 48.3 % but a circulating load of 455.0 % (warning), 60 mm 99.7 % (error); 50 mm has no answer
(the water split Rf leaves 0 to 1). King Example 10.2 itself (one battery) has an underflow of 58.5 % by volume
(warning) and needs 4.286 m of head (+12.5 %, no note).

### 3.18 Design study: the cyclone battery (Prompt 26)
- **Question:** which number of cyclones, spigot diameter and cyclone feed solids give the grinding circuit a
  product P80 of at most 400 µm (my design limit) with an underflow of at most 55 % solids by volume and a
  circulating load of at most 400 % (both engineering judgement - adjustable)?
- **Method:** the Flowsheet studio's grinding template solved to convergence at every combination of 3, 4, 5 and
  6 cyclones, Du 76, 85, 90, 95 and 100 mm and cyclone feed solids of 60, 62, 64 and 66.9 % by mass (80 points),
  once with King's fixed head and once with the head from the flow (Plitt 1976, kP 1). A point that does not
  converge or has no answer is kept as "no result" with its reason.
- **Check:** the grid equals the independent script kit_assets/p26/p26_reference.py in all 160 points (relative
  1e-3). With the default limits exactly 3 of 80 points meet them in each head mode.
- The tables, charts and the empty sections for my conclusion are in docs/DESIGN_STUDY.md.

### 3.6 Crushers (King Sec. 5.3, 5.5-5.6)
- Breakage function B(x; y) (Eq. 5.11) and breakage matrix (Eq. 5.52-5.53).
- Jaw and gyratory crushers: product size from OSS and product type (Eq. 5.35-5.39), simple form
  (Eq. 5.40), King Table 5.3 product types; valid when the feed median is above the OSS.
- Cone crusher: classification-and-breakage model (Eq. 5.46-5.53), solved once from coarse to fine.
- Assumptions: the jaw feed and the cone reference case are chosen for this project; King's capacity
  tables 5.4-5.7 are not included.
- Checks: EX-5.2 (Pass), RG-5.1 and RG-5.2 (reference values).

### 3.7 Grinding mill (King Sec. 5.7)
- Critical speed (Eq. 5.61); simple power model (Eq. 5.65) with the loading factor of King Fig. 5.24;
  Morrell power model (Eq. 5.66-5.75; Eq. 5.73 not used).
- Ball-mill product: perfectly mixed mills with Herbst-Fuerstenau specific rates (the model of King
  Example 10.3); breakage function Eq. 5.11. Marked UNCONFIRMED: those book pages are missing from our PDF.
- Energy laws of Kick, Bond and Rittinger (Eq. 5.29-5.34); Bond: W = 10Wi(1/√P80 − 1/√F80).
- Assumptions: the Table 10.3 mill runs at 70 % of critical with φv 0.45 and ore 3,500 kg/m³ (not given).
- Checks: T-10.3 (differs, explained), RG-6.1, RG-6.2 (reference values).

### 3.8 Dense-medium separation (King Sec. 2.7, 7.2)
- Washability: cumulative floats and sinks, composite of a size-by-density table.
- Partition curves of King Table 7.1 (nine forms), imperfection Ic = EPM/ρ50 (Eq. 7.8), short circuits
  (Eq. 7.6), cut point that changes with size (Gottfried-Jacobsen, Eq. 7.53-7.54, Table 7.5).
- Organic efficiency = actual yield / washability yield at the same ash.
- Assumption: separation inside a density fraction judged at its representative density only.
- Checks: T-10.6 and RG-8.1 (reference values) on the coal of King Table 10.6.

### 3.9 Jig stratification (King Sec. 7.3)
- Two components (Eq. 7.32-7.34); many components by iteration (Eq. 7.24-7.27, 7.41-7.42) from the
  perfectly stratified bed with damping 1/2 to 1e-10; continuous jig with the velocity profile
  v(h) = κh + (1 − κ)h² (Eq. 7.43-7.48); split with a mixed zone (Eq. 7.49-7.51); 2001 points, Simpson's
  rule.
- Limit: one particle size; size effects are not modelled.
- Check: RG-13.1 (reference value, King Fig. 7.7).

### 3.10 Magnetic separation (King Ch. 8)
- κ = ρχ (Eq. 8.25); magnetic volume (Eq. 8.26) and the composite rule (Eq. 8.29); F = Vm·fm
  (Eq. 8.27-8.28); field near a saturated wire (Example 8.1); magnetic circuit (Eq. 8.30-8.34).
- Hopstock drum separator (Eq. 8.37-8.50): fm at the drum surface (Eq. 8.42), critical speed (Eq. 8.46),
  detachment angle (Eq. 8.47), magnetics/middlings/tailing, capacity (Eq. 8.49).
- WHIMS recovery of Dobby and Finch (Eq. 8.51-8.53).
- Assumptions: the drum reference case (R 0.3 m, φ0 0.2 rad, H0 8 × 10⁴ A/m, magnetite in gangue) and the
  capacity inputs are chosen for this project; g = 9.81 m/s².
- Checks: EX-8.1, EX-8.2 (Pass), RG-12.1 (reference value).

### 3.11 Flotation (King Sec. 9.8)
- Batch test R(t) = R∞(1 − exp(−Kt)) (Eq. 9.113-9.114) fitted by least squares.
- Perfectly mixed cell (Eq. 9.125), residence time from the tailing flow (Eq. 9.122-9.124, iterated to
  1e-12), water balance (Eq. 9.129-9.131), bank of cells in series; size factor Φ(dp) (Eq. 9.126, 9.128,
  chart only).
- Assumption: the rate constants of the reference bank are illustrative, not from the book.
- Check: RG-9.1 (reference value).

### 3.12 Bubbles and froth (King Sec. 9.2-9.7)
- Bubble rise (Eq. 9.50-9.59) with the ratio Dbe/Dbh damped by half to 1e-10; collision (Eq. 9.8, 9.14,
  9.25-9.26); sliding time (Eq. 9.27-9.28); gamma-distributed induction times (Eq. 9.36-9.40);
  attachment (Eq. 9.44); detachment (Eq. 9.65); rate constant (Eq. 9.33-9.34).
- Froth: stream function of the gas by finite differences (Eq. 9.66-9.71, the series of Eq. 9.72-9.74 not
  used); weir streamlines and residence times (Eq. 9.87-9.90); transmission γ and lamellar water (first
  terms of Eq. 9.108-9.109).
- Not built: the Plateau-border drainage terms (Eq. 9.91-9.107).
- Checks: EX-9.1a, EX-9.3 (Pass), EX-9.1b, EX-9.2 (differ, explained), RG-14.1 (reference value).

### 3.13 Thickening and filtration (King Ch. 6)
- Settling: Richardson-Zaki (Eq. 6.16) and extended Wilhelm-Naide (Eq. 6.19); batch flux ψ = CV (Eq. 6.1).
- Maximum feed flux by the tangent construction (Eq. 6.21-6.25); rating and design (Eq. 6.27-6.29, with
  Eq. 6.28 in its corrected form); underflow % solids.
- Filtration: constant-pressure filter test (Eq. 6.55-6.57); rotary drum filter (Eq. 6.58).
- Checks: RG-10.1 (reference value), EX-6.2a (Pass), EX-6.2b (differs, explained).

### 3.14 Flowsheet studio (King Sec. 10.3)
- Sequential modular method (Eq. 10.1-10.20): every unit has one feed (several inlets are mixed first) and
  one to three products; the smallest set of tear streams that cuts every loop; units calculated in
  topological order; direct substitution (Eq. 10.19) with optional damping; stops when the largest
  relative change of any tear-stream flow is below 1e-10.
- Plant balance by size, particle type and water (the size change of mills and crushers is counted); both
  closed circuits balance below 1e-9.
- Templates: the grinding circuit of King Examples 10.2-10.4 (fresh feed assumed: 163.2 t/h at 80 %
  solids), a crushing circuit, King Fig. 10.1 with splitters (two tear streams, check FIG-10.1), and a
  rougher-scavenger-cleaner flotation circuit; a builder for any plant from the unit library.
- Plant dashboard: specific energy, recovery, circulating load, water balance, Sankey flows.
- Checks: FIG-10.1 (Pass), RG-7.1, RG-7.2, RG-7.3 (reference values).

### 3.15 Sensitivity studio
- One-way sweep, two-way map, tornado (sorted by swing) and goal seek (Brent's method,
  scipy.optimize.brentq) on any tool model, unit or flowsheet. A run that the model refuses is recorded
  as "no result" (a gap), never as zero.
- Check: SENS-1 (reference value: Bond's law needs P80 100.0 µm for 10.8 kWh/t).

---

## 4. Mass balancing and calibration

King Sec. 10.2: models only show trends until they are calibrated against plant data; the survey
measurements must first be reconciled so that mass is conserved. BeneSim uses the standard least-squares
methods of mineral processing (for example Wills and Finch, *Mineral Processing Technology*, 8th ed.,
2016, Ch. 3).

**Flow reconciliation of any network.** Measured flows x (t/h) with standard deviations σ; node balances
A x = 0 (one row per node, +1 for a stream entering, −1 for a stream leaving); V = diag(σ²).
- residuals r = A x; λ = (A V Aᵀ)⁻¹ r; reconciled flows x̂ = x − V Aᵀ λ;
- global test J = rᵀ (A V Aᵀ)⁻¹ r compared with the 95 % value of χ² with one degree of freedom per node;
  above it, a gross error: the streams with the largest standardised adjustment |x̂ − x|/σ are listed.
- The node balances must be independent (A of full row rank). Any template or builder flowsheet can be
  reconciled (one node per unit).
- Demo: the grinding-circuit survey (160, 395, 560, 380, 166 t/h, σ 2 %) gives J = 4.175, below the 95 %
  value 7.815; the fresh feed reconciles to 163.2 t/h (check MB-1).

**Node with assays (one feed, two products).** Two-product formula C/F = (f − t)/(c − t), recovery
= c(f − t)/(f(c − t)), enrichment ratio c/f. With several components the split s is found by least
squares on the closure residuals, s = Σ(f − t)(c − t)/Σ(c − t)², and the adjusted values close every
balance exactly (check MB-2).

**Cyclone survey and Plitt calibration.** (1) class fractions of feed, underflow and overflow; (2) the
split s = U/F and adjusted fractions by the node balance; (3) actual partition c = s u′/f′; (4) least-squares
fit of c = α + (1 − α)(1 − exp(−0.693(d/d50c)^λ)) (King Eq. 4.146-4.160), SI = exp(−1.572/λ); (5) water
balance and water split Rf; (6) measured volume split S; (7) kS = S/S(kS = 1), then kD and kL, which is
exact because S, d50c and λ are proportional to kS, kD and kL in King Eq. 4.161, 4.168 and 4.169; (8) RMS
of the % passing differences of the calibrated model. Demo survey (synthetic, from the Example 10.2 model
with small invented sampling errors): d50c 250.6 µm, λ 0.7655, kS 1.903, kD 1.043, kL 0.3566, RMS 0.354 %
points. Check CAL-1 calibrates a noise-free survey made with the Example 10.2 model and gets kS 2.0, kD 1.0
and kL 0.362 back within 1e-6. The calibrated factors can be used on the Hydrocyclone page and in the
grinding circuit.

**Uncertainty of the reconciled flows (Prompt 26).** The covariance of the reconciled flows is
V̂ = V − V Aᵀ (A V Aᵀ)⁻¹ A V, the standard covariance of least-squares reconciled values (for example
Narasimhan and Jordache, *Data Reconciliation and Gross Error Detection*, 2000); tiny negative diagonal values
from rounding are set to 0. The square root of its diagonal is the standard deviation of each reconciled flow,
and the 95 % interval is x̂ ± 1.96 sd. Reconciliation uses the node balances as extra information, so every
reconciled flow is known more precisely than it was measured.
- Single node F = C + T, measured 100, 61 and 41 t/h with σ 2, 1 and 1: reconciled 101.333, 60.667 and 40.667 t/h
  (J 0.6667), sd 1.1547, 0.9129 and 0.9129 t/h.
- Grinding survey (fresh feed, mill discharge, cyclone feed, underflow, overflow) 160, 395, 560, 380, 166 t/h,
  σ 2 %: reconciled 163.217, 389.057, 552.274, 389.057, 163.217 t/h; sd 2.2656, 4.9396, 5.2489, 4.9396, 2.2656 t/h
  (the fresh feed 163.2 ± 2.266 t/h against ± 3.2 t/h measured). A V̂ Aᵀ = 0 and V̂ is symmetric.

**Validation with my own data.** [To fill in when I have lab sieve results (docs/P26_FOR_ME.md item 5): put the
file in data/own/ (data/own/README.txt), load it with **Load my lab data** on the Size analysis page and copy the
results here.]

| Sample and date | Sieves | D50 from the data (µm) | D80 from the data (µm) | Best model | Largest error (% points) |
|---|---|---|---|---|---|
| | | | | | |

---

## 5. Book checks

Every check compares a BeneSim result with a value of King (2012) or with a reference value computed for
this project. Status: **Pass** = within tolerance of the expected value and of the book value;
**Differs, explained** = within tolerance of the expected value, the book value differs and the note says
why; **Reference** = no book value, within tolerance of a reference value computed for this project;
**Fail** = anything else. Tolerances are relative. The table is generated from `models.checks.run_all()`.

<!-- BEGIN book checks: written by tests/make_report_notes.py -->
40 checks. Pass: 14; Differs, explained: 7; Reference: 19; Fail: 0.

| ID | Tool | Source | Quantity | Unit | Book | Expected | BeneSim | Status |
|---|---|---|---|---|---|---|---|---|
| T-2.1 | Size analysis | King Table 2.1 | Rosin-Rammler D632 | mm | none | 1.074 | 1.074 | Reference |
| EX-3.1 | Liberation | King Example 3.1, Table 3.1 | Mean grade from the class midpoints (Eq. 3.12) | - | 0.2850 | 0.2850 | 0.2853 | Pass |
| EX-3.2 | Liberation | King Example 3.2 | Upper grade gu at 53 µm (parent 3394 µm, grade 0.504, Dlib 200 µm) | - | 1.158 | 1.158 | 1.158 | Pass |
| RG-13.1 | Jig stratification | Prompt 20, King Fig. 7.7, Eq. 7.32-7.34 | Volume fraction C1 of the heavy component at the top of the bed (h = 1) | - | none | 0.08050 | 0.08046 | Reference |
| EX-8.1 | Magnetic separation | King Example 8.1 | Force on a 100 µm sphere (kappa 1.36e-3) at r = 1.05 mm, phi = 0 | N | 1.490e-11 | 1.490e-11 | 1.488e-11 | Pass |
| EX-8.2 | Magnetic separation | King Example 8.2 | Ampere-turns for 1.2 T in a 2 mm air gap (core 5 cm x 4 cm, iron path 0.598 m, mu_r 300) | A | 3,813 | 3,813 | 3,813 | Pass |
| RG-12.1 | Magnetic separation | Prompt 19, King Eq. 8.42-8.47 | Detachment angle of a particle with 2 % magnetite by volume at 45 rev/min | ° | none | 14.83 | 14.83 | Reference |
| EX-4.1 | Settling velocity | King Example 4.1 | Terminal velocity of a 0.1 mm glass sphere | mm/s | 7.890 | 7.890 | 7.886 | Pass |
| EX-4.1b | Settling velocity | King Example 4.1 | Terminal velocity of a 0.1 mm glass sphere | mm/s | 7.890 | 6.960 | 6.961 | Differs, explained |
| EX-4.2 | Settling velocity | King Example 4.2 | Size of a glass sphere settling at 7.4 mm/s | µm | 104.0 | 103.5 | 103.5 | Pass |
| EX-4.3 | Settling velocity | King Example 4.3 | Terminal velocity of a 0.1 mm glass sphere | mm/s | 7.710 | 7.710 | 7.705 | Pass |
| EX-4.4 | Settling velocity | King Example 4.4 | Terminal velocity of a glass cube of side 0.1 mm | mm/s | 8.570 | 8.690 | 8.690 | Differs, explained |
| EX-10.1 | Vibrating screen | King Example 10.1 | Oversize of a dry woven-wire screen fed 99.4 short t/h | short t/h | 31.30 | 31.20 | 31.17 | Pass |
| EX-4.5 | Hydrocyclone | King Example 4.5 | d50c of magnetite (5,010 kg/m³) from quartz (2,670 kg/m³, 16.5 µm) | µm | 10.65 | 10.65 | 10.65 | Pass |
| EX-10.2 | Hydrocyclone | King Example 10.2 | Underflow solids of three cyclones fed 417.96 t/h | t/h | 254.8 | 258.5 | 258.5 | Differs, explained |
| EX-5.2 | Crushers | King Example 5.2 | b of progeny 7.5 to 5.6 mm from parent 13.4 to 9.5 mm | - | 0.1459 | 0.1458 | 0.1458 | Pass |
| RG-5.1 | Crushers | King Eq. 5.35-5.39 | Product passing the OSS of 100 mm, PT = 0.90 | % | none | 90.10 | 90.10 | Reference |
| RG-5.2 | Crushers | King Eq. 5.46-5.53 | P80 of the cone reference case (CSS 12 mm) | mm | none | 11.50 | 11.51 | Reference |
| T-10.3 | Grinding mill | King Table 10.3 | Net power of the ball mill (Dm 3.51 m, L 4.11 m, Jt = Jb = 35 %) | kW | 616.0 | 657.5 | 657.5 | Differs, explained |
| RG-6.1 | Grinding mill | King Example 10.3 | P80 of the Fig. 10.12 mill (616 kW, 254.8 t/h, one mixer) | µm | none | 386.7 | 386.7 | Reference |
| RG-6.2 | Grinding mill | King Eq. 5.29-5.34 | Specific energy, Wi 12 kWh/t, F80 10,000 µm to P80 100 µm | kWh/t | none | 10.80 | 10.80 | Reference |
| FIG-10.1 | Flowsheet studio | King Fig. 10.1 | Smallest number of tear streams that cut every loop | - | 2.000 | 2.000 | 2.000 | Pass |
| RG-7.1 | Flowsheet studio | King Examples 10.2-10.4 | Circulating load, cyclone underflow over fresh feed | % | none | 238.4 | 238.5 | Reference |
| RG-7.2 | Flowsheet studio | King Sec. 10.3 | Circulating load, screen oversize over fresh feed | % | none | 89.40 | 89.42 | Reference |
| RG-7.3 | Flowsheet studio | King Sec. 9.8 and 10.3 | Cu recovery to the cleaner concentrate | % | none | 89.98 | 89.98 | Reference |
| T-10.6 | Dense-medium separation | King Table 10.6 | Cumulative floats yield at 1.40 of the composite coal | % | none | 78.04 | 78.04 | Reference |
| RG-8.1 | Dense-medium separation | King Sec. 7.2, Table 7.1 | Clean-coal yield, cut 1.50, Ic 0.02, form 3 (logistic) | % | none | 83.04 | 83.04 | Reference |
| RG-9.1 | Flotation | King Sec. 9.8, Eq. 9.122-9.131 | Cu recovery of the reference bank (6 cells of 20 m³) | % | none | 89.90 | 89.90 | Reference |
| EX-9.1a | Bubbles and froth | King Example 9.1, Eq. 9.50-9.59 | Rise velocity Ub of a clean 0.5 mm bubble in a butanol solution | m/s | 0.05600 | 0.05650 | 0.05644 | Pass |
| EX-9.1b | Bubbles and froth | King Example 9.1, Eq. 9.50-9.59 | Rise velocity Ub of a clean 2 mm bubble in a butanol solution | m/s | 0.1320 | 0.1240 | 0.1242 | Differs, explained |
| EX-9.2 | Bubbles and froth | King Example 9.2, Eq. 9.55-9.59 | Rise velocity Ub of a 0.5 mm bubble carrying 5 galena cubes of 100 µm | m/s | 0.01600 | 0.02980 | 0.02981 | Differs, explained |
| EX-9.3 | Bubbles and froth | King Example 9.3, Eq. 9.8-9.44 | Attachment efficiency EA of 100 µm galena on a 0.5 mm bubble | - | 0.6360 | 0.6510 | 0.6507 | Pass |
| RG-14.1 | Bubbles and froth | Prompt 21, King Sec. 9.7, Eq. 9.66-9.108 | Froth transmission gamma with R'B 0.2 and sigma 0 | - | none | 0.6388 | 0.6388 | Reference |
| RG-10.1 | Thickening and filtration | King Sec. 6.2, Fig. 6.5 | Maximum feed flux fmax of the flocculated gold ore | kg/(m² s) | none | 0.09455 | 0.09455 | Reference |
| EX-6.2a | Thickening and filtration | King Example 6.2 | Slope of t/V against V | s/m⁶ | 25,400 | 26,110 | 26,110 | Pass |
| EX-6.2b | Thickening and filtration | King Example 6.2 | Specific cake resistance alpha | m/kg | 1.020e11 | 1.671e10 | 1.671e10 | Differs, explained |
| MB-1 | Mass balance | Prompt 15 A (least squares) | Reconciled fresh feed | t/h | none | 163.2 | 163.2 | Reference |
| MB-2 | Mass balance | Prompt 15 B | Cu recovery from f 1.039, c 11.28, t 0.1144 % Cu | % | none | 89.90 | 89.90 | Reference |
| CAL-1 | Mass balance | Prompt 15 C, King Example 10.2 | 1 + largest relative error of kS, kD and kL | - | none | 1.000 | 1.000 | Reference |
| SENS-1 | Sensitivity studio | Prompt 17, King Eq. 5.29-5.34 | P80 that needs 10.8 kWh/t (Wi 12 kWh/t, F80 10,000 µm) | µm | none | 100.0 | 100.0 | Reference |

Notes of the checks:

- **T-2.1**: The book prints the data only; the expected value was computed for this project.
- **EX-3.1**: Simpson's rule on the cumulative distribution (Eq. 3.13) gives 0.281; the true mean of the distribution is 0.275, which gives fractional liberations of 0.364 (mineral) and 0.276 (gangue).
- **EX-3.2**: The book prints delta = 0.243, although delta0 = 2.0 and (200/3394)^0.5 give 0.485; gu and gl are the same with either value, as the (dp1/dp)^0.2 form is the larger one. The book's a = g1*gam and b = (1 - g1)*gam (as_in_example) are used here; BeneSim's default a = chi1*gam, b = (1 - chi1)*gam keeps the mean progeny grade equal to the parent grade (the same when g1 = 0.5).
- **RG-13.1**: King Fig. 7.7 values: 3300 and 2670 kg/m³, heavy Cf 0.8, alpha 0.02 m³/kg; a = 12.6 and R = 25948, so C1(0) = 0.99996 and C1(0.5) = 0.9794. The many-component iteration gives the same profile.
- **EX-8.1**: dH2/dr = -3.327e10 A²/m³, Vm = 3.559e-16 m³ and fm = 4.18e4 N/m³, so F = Vm fm = 1.49e-11 N.
- **EX-8.2**: Flux 2.40e-3 Wb; the gap needs 1,910 and the iron 1,903 ampere-turns; 800 turns need 4.77 A.
- **RG-12.1**: Reference case of Prompt 19 (assumed values): R 0.3 m, phi0 0.2 rad, H0 8e4 A/m, magnetite kappa 3.0 and 5180 kg/m³ in gangue of 2650 kg/m³; fm = 8.422e5 N/m³, Vm/vp = 0.02941 and the critical speed 52.80 rev/min. With phi_T 20 degrees the particle goes to the tailing.
- **EX-4.1**: Uses Eq. 4.93 as the book prints it (Phi1 in place of Ar), only to reproduce the book; BeneSim's default form is check EX-4.1b.
- **EX-4.1b**: BeneSim uses the Archimedes number Ar = 0.75*Phi1 in Karamanev's Eq. 4.93. The book prints Phi1 in its place; as printed the equation does not reduce to Stokes' law (CD*Rep tends to 20.8, not 24) and gives velocities up to 15 % too high, so the book's 7.89 mm/s is higher.
- **EX-4.2**: Route 2: Phi2 = VT*^3, CD from Eq. 4.94, Rep = CD*Phi2. Concha-Almendra (Eq. 4.109) gives 104.0 µm.
- **EX-4.3**: Stokes' law, Eq. 4.113; Rep = 0.582 is below 1, so the law applies.
- **EX-4.4**: The book prints 8.57e-3 m/s, which does not follow from its own VT* of 0.273 (that gives 8.70e-3 m/s). BeneSim gets VT* = 0.272 and 8.69e-3 m/s.
- **EX-10.1**: Fig. 10.5 (the simulator form) gives the width as 0.8 ft, the text 0.88 ft; 0.8 ft reproduces the book (oversize 31.3, undersize 68.1 short t/h, AUF 1.58). With 0.88 ft the oversize is 30.6 short t/h and the AUF 1.44.
- **EX-4.5**: Eq. 4.145 with m = 0.5 (Stokes regime): d50c = 16.5*(1670/4010)^0.5.
- **EX-10.2**: The book does not give the ore density; BeneSim assumes 3,500 kg/m³, which sets the solids volume fraction (0.366) and through it S, d50c and the water split. The book (Fig. 10.7) gives 254.8 t/h at 82.9 % solids; BeneSim 258.5 t/h at 83.2 %, within 3 %.
- **EX-5.2**: Eq. 5.11 with K = 0.3, n1 = 0.45, n2 = 3.2 and the parent at the representative size sqrt(13.4 x 9.5) mm: b = B(7.5) - B(5.6) = 0.14583.
- **RG-5.1**: Reference value computed for this project: KU = 0.5719, so P(OSS) = 1 - exp(-(1/KU)^1.5) = 90.10 %, close to PT as King intends.
- **RG-5.2**: Reference value computed for this project: feed of 10 root-2 classes from 64 mm (F80 43.8 mm), alpha1 0.6, alpha2 2.0, n 2, K 0.3, n1 0.5, n2 2.5; reduction ratio 3.81.
- **T-10.3**: King Table 10.3 gives 560 kW and Fig. 10.12 gives 616 kW net, but the book does not give the mill speed or slurry values, so these are assumed: 70 % of critical speed, E 0.4, U 1, phi_v 0.45, ore 3,500 kg/m³, balls 7,800 kg/m³, overflow discharge.
- **RG-6.1**: Reference value computed for this project. The model comes from King's pages 202-252, which are missing from our PDF (UNCONFIRMED): a perfectly mixed mill with Herbst-Fuerstenau rates, S1E 0.6 t/kWh, zeta1 0.8, zeta2 -0.312, K 0.72, n1 0.748, n2 3.7. F80 557.7 µm.
- **RG-6.2**: Reference value computed for this project: W = 10 x 12 x (1/sqrt(100) - 1/sqrt(10000)) = 10.8 kWh/t, 1,080 kW at 100 t/h.
- **FIG-10.1**: King tears streams 3 and 5; BeneSim tears the mill product and the rougher feed (the mixed feed of the rougher, which lies on both rougher loops). With splitters for the units and 100 t/h of fresh feed, the rougher feed is 129.870 t/h.
- **RG-7.1**: Reference value computed for this project: 163.2 t/h of an assumed fresh feed, the three Plitt cyclones of Example 10.2 (ore 3,500 kg/m³) and the ball mill of Fig. 10.12 (616 kW, one mixer). King Example 10.4 reports about 160 t/h of overflow and 294.5 t/h of underflow for the real plant, which also has a rod mill and an untabulated feed.
- **RG-7.2**: Reference value computed for this project: 150 t/h of the cone crusher test feed on a Karra screen (16 mm aperture, 2.4 m x 6.0 m) closed with the cone crusher of Prompt 6.
- **RG-7.3**: Reference value computed for this project; the rate constants are illustrative, not from the book. The feed of RG-9.1 (100 t/h at 30 % solids) with the cleaner tailing and scavenger concentrate goes to a rougher of 4 cells; cleaner 3 cells, scavenger 4 cells, all of 20 m³ with concentrates at 35 % solids. The final concentrate is 8.429 t/h at 11.09 % Cu.
- **T-10.6**: Reference value computed for this project from the book data: the size-by-size table 10.6c weighted by the size fractions of 10.6a gives 78.04 % floats at 1.40, at 4.64 % ash (whole coal 13.58 % ash).
- **RG-8.1**: Reference value computed for this project: the Table 10.6 coal with no short circuits gives 83.04 % clean coal at 5.53 % ash, reject ash 52.98 % and an organic efficiency of 99.54 %; a perfect cut at 1.50 gives 83.43 % at 5.53 %.
- **RG-9.1**: Reference value computed for this project; the rate constants are illustrative, not from the book. 100 t/h at 30 % solids (3 % chalcopyrite, 34.63 % Cu) in 6 cells of 20 m³ with gamma 1 and a concentrate at 35 % solids gives 89.90 % Cu recovery in a concentrate of 11.28 % Cu.
- **EX-9.1a**: Butanol solution: surface tension 0.052 N/m, 999.1 kg/m³, 0.001 Pa s; Phi 1632, CD 2.049 and the ratio Dbe/Dbh iterated to 1e-10 (0.9991). The book prints 2 figures.
- **EX-9.1b**: CD 0.98 (Phi above 1.14e4). Ub and the ratio Dbe/Dbh depend on each other; iterated to 1e-10 the ratio is 0.760 and Ub 0.124 m/s. The book stops after one step at a ratio of 0.81 and prints 0.132 m/s (0.136 m/s measured).
- **EX-9.2**: Load 573.0 kg/m³ (5 cubes of 100 µm at 7500 kg/m³), Phi 696 and CD 3.14. The book prints CD 11.21, which is Eq. 9.58 without its factor 0.28, and so Ub 0.016 m/s.
- **EX-9.3**: Ub 0.016 m/s (the book's value), vT 0.022 m/s, induction times with mean 0.1 s and variance 0.09 s2: EC 0.0946, ts_max 0.0285 s, never-attaching fraction 0.2827 (book 0.283) and K 0.657 1/s (book 0.642). EA is integrated numerically; the book's 0.636 is within 3 %.
- **RG-14.1**: Reference value computed for this project (assumed froth: H' 0.6, Wh' 0.3, alpha 0.3): the stream function by finite differences, the weir streamlines (tau' 0.199 to 0.888) traced with solve_ivp; gamma = 1 - alpha = 0.700 without film breakage.
- **RG-10.1**: Reference value computed for this project: Richardson-Zaki settling (vTF 0.778 mm/s, rF 0.973e-3 m³/kg, n 4.65) gives CI 363.8 kg/m³ and fmax 0.09455 kg/(m² s) = 8.169 t/(m² day), by the closed form (Eq. 6.22-6.25) and by the numerical tangent (Eq. 6.21) alike.
- **EX-6.2a**: A least-squares line through the 12 points (the 11th volume read as 0.22, not the misprinted 0.28) gives slope 26109 s/m⁶ and intercept 17030 s/m³; the book reads 2.54e4 and 17160 from its graph (2.8 % and 0.8 % apart, within 3 %).
- **EX-6.2b**: BeneSim uses k1 = 2 Ac^2 x slope (Eq. 6.57) with Ac = 0.16 m²: k1 1336.8 and alpha 1.671e10 m/kg (Rm 4.087e11 1/m). The book computes k1 = 8.13e3 and alpha = 1.02e11 by multiplying the slope by the area instead of the area squared.
- **MB-1**: Reference value computed for this project: measured 160.0, 395.0, 560.0, 380.0 and 166.0 t/h (fresh feed, mill discharge, cyclone feed, underflow, overflow) with sigma 2 % of each, nodes sump, cyclone and mill, reconcile to 163.217, 389.057, 552.274, 389.057 and 163.217 t/h; J 4.175 is below the 95 % value 7.8147.
- **MB-2**: Reference value computed for this project; same as the Prompt 10 bank (RG-9.1): C/F 0.082808 (8.280 t/h of concentrate from 100 t/h) and enrichment ratio 10.857.
- **CAL-1**: Reference value computed for this project: a survey made with cyclone_plitt (King Example 10.2 on the 15-mesh grid, ore 3,500 kg/m³ assumed, kS 2.0, kD 1.0, kL 0.362) is calibrated back to kS 2.0, kD 1.0 and kL 0.362 within 1e-6, with alpha = Rf = 0.2532 and d50c 243.7 µm.
- **SENS-1**: Reference value computed for this project: 10 x 12 x (1/sqrt(100) - 1/sqrt(10,000)) = 10.8 kWh/t, so Brent's method between 50 and 500 µm finds P80 = 100.0 µm.
<!-- END book checks -->

---

## 6. Corrections to the printed book

BeneSim follows the book except where the printed text has a slip (the Help page lists the same):

| Place in King (2012) | What BeneSim does instead |
|---|---|
| Eq. 4.93 | Karamanev's equation uses the Archimedes number (0.75Φ1), not Φ1 as printed (check EX-4.1b). |
| Example 4.4 | The book prints 8.57 mm/s, but its own numbers give 8.69 mm/s (check EX-4.4). |
| Example 10.1 | The screen needs the 0.8 ft width of Fig. 10.5, not the 0.88 ft of the text (check EX-10.1). |
| Cone crusher | The classification condition prints "≤ d2" where it should read "≥ d2". |
| Eq. 5.69 | The mill volume prints a factor 2 where the geometry of the two conical ends gives 1/3. |
| Eq. 6.28 | The thickener rating equation is printed upside down; BeneSim uses the form that follows from the book's own tangent construction. |
| Example 6.2 | The filter test multiplies by the filter area instead of its square (check EX-6.2b). |
| Example 3.2 | The book prints δ = 0.243 where its δ0 = 2.0 and sizes give 0.485 (gu and gl are the same either way), and takes a = g1γ, b = (1 − g1)γ; BeneSim's default keeps the mean progeny grade equal to the parent grade (check EX-3.2). |
| Example 9.1 | The iteration for the 2 mm bubble stops after one step, so the book's 0.132 m/s is too high (check EX-9.1b). |
| Example 9.2 | The drag coefficient is Eq. 9.58 without its factor 0.28, so the book's 0.016 m/s is too low (check EX-9.2). |

Smaller points: the book shortens three constants of the partition curves (0.693 = ln 2, 1.572 = 1.5725,
2.1972 = 2 ln 3) and King Table 7.1 prints 0.693 in forms 5 and 6; BeneSim uses the full values, so every
curve cuts at exactly 0.5. Example 6.2 prints the 11th filtrate volume as 0.28, a misprint for 0.22.

---

## 7. Limits

- **Steady state only**: no start-up, surges or process control.
- **Trends until calibrated** (King Sec. 10.2): the book examples show how a unit responds; a real plant
  needs calibration (only the hydrocyclone has a calibration tool).
- Each model is valid only inside the ranges stated on its page; the page warns outside them.
- **Ball-mill product model unconfirmed**: King's pages 202-252 are missing from our PDF; it rests on a mass
  balance and the published Herbst-Fuerstenau rate model. Still unconfirmed after Prompt 26 (no photos of the
  pages yet).
- **Validity limits** (section 3.17): a cyclone underflow above 64 % solids by volume is outside the range
  where the model can be trusted; Plitt's model does not predict roping.
- **Assumed values** where the book gives none: ore density 3,500 kg/m³ in Example 10.2, mill speed and
  slurry for Table 10.3, the grinding-circuit fresh feed, the jaw feed, the cone, drum and froth reference
  cases, the flotation rate constants (illustrative), the demo survey (synthetic).
- Not built: crusher capacity tables (King Tables 5.4-5.7), Bond's correction factors, Eq. 5.73 of the
  Morrell model, Eq. 4.170, the Plateau-border drainage of the froth (Eq. 9.91-9.107), entrainment in
  flotation (so a cleaner cannot reject non-floating gangue).
- Jig: one particle size only. Dense-medium: separation judged at the representative density of a fraction.
- Mass balance: flows and one-node assays; no full multi-node assay reconciliation.

---

## 8. Ideas for future work

- Calibration tools for the other units (screen, mill rates, flotation rate constants) from survey data.
- Full multi-node mass balancing with assays and size fractions (bilinear reconciliation).
- Entrainment and froth drainage in flotation, so cleaner circuits can raise the grade.
- Dynamic simulation (surge bins, start-up, control loops).
- Population-balance mill models checked against King Ch. 5 once the missing pages are available, and
  King's capacity tables for crushers.
- Cost estimation (capital and operating) and optimisation of a whole circuit.
- More units: spirals, shaking tables, electrostatic separators, rod and SAG mills.
- A public web version (docs/DEPLOY.md) for classroom use.
