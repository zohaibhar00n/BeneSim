# BeneSim user guide

BeneSim simulates mineral processing units and whole plants with the models of R.P. King,
*Modeling and Simulation of Mineral Processing Systems* (2nd ed., SME, 2012). This guide shows how to
start it, how every page is laid out, what each tool does and which number you should see when you try
its book example.

Contents
1. Starting BeneSim
2. The page layout
3. The tools (one section each)
4. The Flowsheet studio
5. Mass balance and calibration
6. Projects and the Library
7. The Case manager
8. The Sensitivity studio
   8a. The Design study
9. The Report page
10. The Book checks page
11. Troubleshooting
12. Limits of the models
13. Screenshots to take

---

## 1. Starting BeneSim

BeneSim runs on your own computer and needs no internet. It opens in your web browser.

**The easy way.** Open the BeneSim folder and double-click **run_app.bat**. A black terminal window
opens and, after a few seconds, your browser shows BeneSim at http://localhost:8501. Keep the terminal
window open while you work; closing it stops BeneSim.

**From a terminal.** Open a terminal (PowerShell or Git Bash) in the BeneSim folder and type:

```
.venv/Scripts/python.exe -m streamlit run app.py
```

**Stopping.** Press Ctrl+C in the terminal window, or close it.

**First time on a new computer.** BeneSim needs Python 3 and its packages. In the BeneSim folder type
once:

```
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

**Light or dark.** BeneSim follows your computer's setting. To change it, open the menu at the top
right of the page (three dots) > Settings > Light or Dark. Light is easier to read on a projector.

![Home page](screenshots/home.png)

**Home.** The Home page opens with a dark band: the headline, **Open Flowsheet studio**, **Take the tour**
(five short steps with links) and **Load demo project**, and four numbers counted from the code (tools,
equations, King chapters, and checks failing, e.g. 0 of 40). Under it, **Verified against the book** reads the
checks in one sentence ("40 checks: 14 match King's printed result, 7 differ for a documented reason, 19 are
reference values, 0 fail") with a bar of the same shares, then a card for every tool. The sidebar on the left holds the navigation, grouped as Start, Particles,
Classification, Comminution, Plant, Separation and Evidence, then the **Project** menu, the number of
report items and saved cases, the **Animations** switch with **Replay intro**, and **Reset all**, which
clears everything after asking.

**The starting animation.** When BeneSim opens, a short intro (about 3 seconds) covers the screen: the
BeneSim hydrocyclone draws itself, coarse amber particles swirl down and leave through the spigot while
fine teal ones rise out through the vortex finder, and the name and "Mineral Processing Simulation
Suite" appear. Click anywhere (or on **Skip**, bottom right) to close it at once. It shows once per
browser session; **Replay intro** in the sidebar shows it again, for example at the start of a demo, and
so does **Reset all**.

---

## 2. The page layout

Every tool page is built the same way, so once you know one page you know them all.

![Parts of a tool page](screenshots/page_layout.png)

1. **Header** - the group (for example Classification), the tool's name and purpose, and badges with the
   King reference and "Steady state".
2. **Settings panel** - on the left, about a third of the width. It starts with the **Load book example**
   button, then the inputs in sections: **Feed**, **Equipment**, **Operating conditions** and **Model**.
   Every label shows its unit, for example "Feed rate (t/h)". Hover over the small question mark for help
   and the allowed range.
3. **Result cards** - three to five key results with their units, on the right. After **Load book
   example** a badge under the cards says how close BeneSim is to the book, for example "Matches King
   Example 10.1 within 1.0 %".
4. **Result tabs** - **Charts** (move the mouse over a chart to read values; the camera icon saves it as a
   picture), **Table** (the numbers behind the charts), **Equations** (King's equation numbers with the
   values used), **Model notes** (the model, its assumptions and its limits) and **Book check** (BeneSim
   against the book's worked example).
5. **Actions** - **Add to report** stores the results for the Word report, **Save case** keeps a named
   snapshot for the Case manager, **Download Excel** saves the tables.
6. **Status line** - at the bottom: the model, its King reference and how long the calculation took.

Most pages update as soon as you change an input. Slow calculations (a whole flowsheet, a two-way map,
the report) wait for a **Run** button and show a progress box.

**Animations.** The **Animations** switch at the bottom of the sidebar is on when BeneSim starts. With
it on, a page fades in when you open it, the result cards appear one after another and lift a little
under the mouse, the tool cards on Home lift and turn teal at the edge, a book badge pops when the
example matches the book, buttons press in, and a small green check mark pops up after **Add to report**
and **Save case** (next to the usual message). Seven tools also get an animated chart at the end of
their **Charts** tab. Press **Play** (or drag the slider) to step through it; it starts paused and
shows only results of the models:

| Tool | Animated chart |
|---|---|
| Settling velocity | Particles of half, the same and twice the size falling in a 1 m column at their terminal velocities; the slider is the time |
| Hydrocyclone (Plitt model) | Partition curve and product size curves for 8 spigot diameters |
| Grinding mill, Ball-mill product | Product size curve for 8 net powers from 0.25 to 2 times the current one |
| Flotation, bank of cells | Cumulative recovery and grade, one cell more in each frame |
| Jig stratification | Switch on **Animate α from poor to sharp stratification**: the bed profile for 8 values of α from 0.001 to 0.5 m³/kg |
| Dense-medium separation | The clean coal moving along the washability curve as the cut density steps from 1.30 to 1.90 t/m³ |
| Flowsheet studio, Convergence tab | Switch on **Replay convergence** and press **Replay**: the stream labels and the circulating load pass by pass (up to 40 passes) |

Turn **Animations** off for a calm screen: every page then looks exactly as without motion and the
animated charts are hidden. BeneSim also turns all motion off by itself when your computer asks for
less motion (Windows: Settings > Accessibility > Visual effects > Animation effects off).

**Colours.** The feed is always slate grey, the first product teal, the second amber, the third blue;
recycle streams are amber and dashed. Messages: red for an input that cannot be used, amber when a model
is used outside its valid range, blue for notes.

---

## 3. The tools

For each tool: what it does, the inputs, the results, and one example to try. Open the tool from the
sidebar and press **Load book example**; the numbers below are the ones you should see. Each example is
also a book check (Section 10).

### 3.1 Size analysis (Particles)

![Size analysis](screenshots/size_analysis.png)

- **What it does:** fits a sieve analysis with four distribution models (Rosin-Rammler, log-normal,
  logistic, Gates-Gaudin-Schuhmann; King Ch. 2) and finds D50 and D80.
- **Inputs:** a table of sieve sizes (µm) and % passing or mass retained; paste two columns from Excel if
  you like. Solids rate, % solids and density for the feed it makes.
- **Results:** D50, D80, the best model and its errors; size curves on log axes.
- **Try:** King Table 2.1 is loaded. The Rosin-Rammler size D63.2 is **1.074 mm** (check T-2.1). Press
  **Use as feed in other tools** to keep this feed for the other pages.

### 3.2 Liberation (Particles)

![Liberation](screenshots/liberation.png)

- **What it does:** the liberation spectrum of a feed (beta distribution, King Sec. 3.1) and the
  Andrews-Mika diagram of a parent particle (King Sec. 3.4).
- **Inputs:** a 12-class grade table or L0, L1, mean and standard deviation; for Andrews-Mika the parent
  size, grade, liberation size and progeny size.
- **Results:** mean grade, fractional liberation of mineral and gangue; attainable region and progeny
  grade distribution.
- **Try:** **Liberation spectrum** shows King Table 3.1: mean grade **0.285** from the class midpoints
  (check EX-3.1), 36.4 % liberation of the mineral. Switch **Tool** to **Andrews-Mika diagram**: at 53 µm
  the upper grade gu is **1.158** (check EX-3.2). **Use as feed** turns the grade classes into a feed.

### 3.3 Settling velocity (Particles)

![Settling velocity](screenshots/settling.png)

- **What it does:** the terminal settling velocity of a particle from its size, or the size from the
  velocity (King Sec. 4.5), for spheres and non-spherical particles.
- **Inputs:** size (µm) or velocity (mm/s), particle and fluid density (kg/m³), viscosity (mPa s),
  sphericity, method.
- **Results:** velocity, Reynolds number, drag coefficient, flow regime; drag curves and velocity
  against size.
- **Try:** King Example 4.1 (0.1 mm glass sphere) gives **6.961 mm/s** (check EX-4.1b; the book's
  7.89 mm/s comes from a misprint, see the Book check tab). Switch **Calculate** to "Size from velocity" for
  Example 4.2: **103.5 µm** at 7.4 mm/s.

### 3.4 Vibrating screen (Classification)

![Vibrating screen](screenshots/screen.png)

- **What it does:** oversize, undersize and efficiency of a vibrating screen with the Karra model (King
  Sec. 4.2).
- **Inputs:** feed, aperture and wire diameter (mm), screen length and width (m), angle, deck, wet or dry,
  bulk density. **Imperial units** switches to short t/h, ft and in.
- **Results:** oversize and undersize flows, efficiency, cut size d50, AUF (above 1 means overloaded).
- **Try:** King Example 10.1. Switch on **Imperial units**: oversize **31.17 short t/h** (check EX-10.1),
  efficiency 83.8 %, AUF 1.569 (amber: overloaded).

### 3.5 Hydrocyclone (Classification)

![Hydrocyclone](screenshots/hydrocyclone.png)

- **What it does:** cut size, sharpness and water split of a battery of hydrocyclones with the Plitt model
  (King Sec. 4.6), or a simple given partition curve.
- **Inputs:** feed, number of cyclones, dimensions Dc, Di, Do, Du and height (m), feed head or pressure,
  ore density, calibration factors.
- **Results:** d50c, sharpness λ, water to underflow, % solids of underflow and overflow; partition
  curves and the cyclone drawn to scale.
- **Try:** King Example 10.2: d50c **243.7 µm**, λ 0.7631, 25.3 % of the water to the underflow, underflow
  **258.5 t/h** at 83.2 % solids (check EX-10.2; the book gives 254.8 t/h, 1.4 % apart, because the book
  gives no ore density and BeneSim assumes 3,500 kg/m³).
- **Validity message:** that underflow is 58.5 % solids by volume, so the page shows the amber warning
  "Dense underflow: roping is likely" under the cards (**Why?** gives its basis). Change the limits under
  **Validity limits**; **Reset** puts them back to 55 % and 64 %.
- **Feed head: Fixed / From flow.** King's model takes the head H as an input. Choose **From flow (Plitt
  1976)** under Operating conditions and the head comes from the feed itself, with Plitt's pressure
  equation; the cards then show the **Feed head H** and the **Feed pressure**. Try: Example 10.2 needs
  **4.286 m** (80.52 kPa) instead of 3.81 m. Under **Calibrate kP from a measured head** type a head
  measured on the plant: 3.81 m gives kP **0.8890**; **Use this kP** puts it into the kP input.

### 3.6 Crushers (Comminution)

![Crushers](screenshots/crushers.png)

- **What it does:** the product size of a jaw or gyratory crusher and of a cone crusher, with the breakage
  function (King Sec. 5.3-5.6).
- **Inputs:** feed, OSS or CSS (mm), product type, the cone's classification and breakage parameters,
  optional rated capacity.
- **Results:** F80, P80, reduction ratio, % passing the setting; classification function and breakage
  matrix.
- **Try:** the jaw crusher (OSS 100 mm, PT 0.90): P80 **78.62 mm**, **90.1 %** passing the OSS (check
  RG-5.1). Switch **Crusher type** to **Cone**: P80 **11.51 mm** (check RG-5.2).

### 3.7 Grinding mill (Comminution)

![Grinding mill](screenshots/grinding.png)

- **What it does:** three tools: **Mill power** (critical speed, simple and Morrell models), **Ball-mill
  product** (perfectly mixed mills) and **Bond energy** (King Sec. 5.7).
- **Inputs:** mill diameter and length (m), filling, speed (% of critical), densities; for the product the
  power (kW), feed rate and breakage parameters; for Bond the work index, F80 and P80.
- **Results:** power (kW), product P80, specific energy (kWh/t).
- **Try:** **Mill power** for the mill of King Table 10.3: critical speed 22.58 rev/min, net power
  **657.5 kW** (check T-10.3). **Ball-mill product**: P80 **386.7 µm** (check RG-6.1). **Bond energy**:
  **10.80 kWh/t** and 1,080 kW (check RG-6.2).

### 3.8 Dense-medium separation (Separation)

![Dense-medium separation](screenshots/dense_medium.png)

- **What it does:** clean-coal yield and ash at a cut density from coal washability and a partition curve
  (King Sec. 2.7 and 7.2).
- **Inputs:** washability table, cut density, imperfection or EPM, curve form (nine forms), short circuits,
  cut point changing with size.
- **Results:** clean-coal yield and ash, reject ash, ideal yield, organic efficiency.
- **Try:** the coal of King Table 10.6 cut at 1.50: **83.0 %** clean coal at 5.5 % ash, organic
  efficiency 99.5 % (check RG-8.1).

### 3.9 Jig stratification (Separation)

![Jig stratification](screenshots/jig.png)

- **What it does:** how a jig bed stratifies by density, and the light and heavy products at a cut height
  (King Sec. 7.3).
- **Inputs:** components (density in kg/m³ and feed fraction), stratification constant α (m³/kg), cut
  height, mixed zone, continuous jig.
- **Results:** light-product yield, recovery of each component; volume fractions against bed height.
- **Try:** King Fig. 7.7 (3300 and 2670 kg/m³): light-product yield **17.9 %**; the heavy component's volume
  fraction at the top of the bed is **0.0805** (check RG-13.1).

### 3.10 Magnetic separation (Separation)

![Magnetic separation](screenshots/magnetic.png)

- **What it does:** four tools: **Force on a particle**, **Magnetic circuit**, **Drum separator** and
  **WHIMS** (King Ch. 8).
- **Inputs:** particle size, susceptibility and density, field and gradient; circuit dimensions; drum
  radius, speed and field.
- **Results:** magnetic force, ampere-turns, detachment angle and product, WHIMS recovery.
- **Try:** **Force on a particle** (Example 8.1): **1.488 × 10⁻¹¹ N** (check EX-8.1). **Magnetic
  circuit** (Example 8.2): **3,813** ampere-turns (check EX-8.2). **Drum separator**: a particle with 2 %
  magnetite leaves at **14.83°** at 45 rev/min and goes to the tailing (check RG-12.1).

### 3.11 Flotation (Separation)

![Flotation](screenshots/flotation.png)

- **What it does:** fits rate constants to a batch test, and computes the recovery and grade of a bank of
  perfectly mixed cells (King Sec. 9.8).
- **Inputs:** feed (t/h, % solids), minerals table (mass %, density, assay, rate classes), number and
  volume of cells, froth transmission γ, concentrate % solids.
- **Results:** recovery, concentrate and tailing grade, mass pull, residence time per cell.
- **Try:** the reference bank (6 cells of 20 m³; illustrative rate constants): **89.9 %** Cu recovery at
  **11.28 %** Cu (check RG-9.1). **Batch test** gives R∞ 90.0 % and K 0.8000 1/min.

### 3.12 Bubbles and froth (Separation)

![Bubbles and froth](screenshots/froth.png)

- **What it does:** three tools: **Bubble rise**, **Collision and attachment** and **Froth** (King Sec.
  9.2-9.7).
- **Inputs:** bubble size, liquid properties, particle size and density, induction times; froth height,
  weir height, stability.
- **Results:** rise velocity, collision and attachment efficiencies, rate constant; froth transmission γ.
- **Try:** **Bubble rise** (Example 9.1, 0.5 mm bubble): Ub **0.05644 m/s** (check EX-9.1a). **Collision
  and attachment** (Example 9.3): EA **0.6507** (check EX-9.3). **Froth**: γ **0.6388** (check RG-14.1);
  **Use this gamma in Flotation** sends it to the Flotation page.

### 3.13 Thickening and filtration (Separation)

![Thickening and filtration](screenshots/dewatering.png)

- **What it does:** thickener area and underflow from batch settling data, and filter constants and drum
  filter output (King Ch. 6).
- **Inputs:** settling data set or own constants, solids feed (t/h), target underflow (kg/m³) or area
  (m²); filter test data, pressure, drum size and speed.
- **Results:** maximum feed flux, area and diameter, underflow % solids; filter slope, specific cake
  resistance, filtrate and cake rates.
- **Try:** the gold ore of King Fig. 6.5: fmax **8.169 t/(m² day)**, area **503.3 m²** (check RG-10.1).
  Switch **Calculation** to **Filter**: King Example 6.2 slope **26,110 s/m⁶** (check EX-6.2a).

---

## 4. The Flowsheet studio (Plant)

The Flowsheet studio solves whole plants with recycle streams by the sequential modular method of King
Sec. 10.3. It has two tabs, **Templates** and **Builder**, which share the same results tabs.

![Flowsheet studio, Overview](screenshots/flowsheet_overview.png)

**Templates.** Choose a ready-made plant under **Template**: the **grinding circuit** of King Examples
10.2-10.4 (sump, three cyclones, ball mill), the **crushing circuit** (screen and cone crusher), **King
Fig. 10.1 (splitters)**, **Rougher-scavenger-cleaner flotation** and **Attock placer sand (wet gravity
plant)** of the CEP. Change a unit in its expander and press **Run**. Try: the grinding circuit gives **163.2 t/h** of product and a circulating load of
**238.5 %** (check RG-7.1); the crushing circuit 89.4 % (check RG-7.2); the flotation circuit 90.0 %
recovery (check RG-7.3); the Attock placer plant 78.7 % gold recovery with its placeholder settings
(docs/QUESTIONS.md 327-331).

**Validity messages.** The grinding template now shows a red message: its cyclone underflow holds 87.5 %
solids by mass, which is 66.7 % by volume, denser than a random packing of equal spheres (about 64 %), so a
real cyclone would rope long before it got there. Plitt's model has no spigot-capacity limit, which is why it
gives this answer at all; the message is intended and the Overview shows it with its basis under **Why?**.
The **Design study** page (Plant) looks for a cyclone battery that stays inside the limits, which you can
change under **Validity limits** in the settings.

**Feed head of the cyclones.** In the grinding template's **Cyclones** expander, **Feed head** switches between
**Fixed (King)** (3.81 m whatever the flow) and **From flow (Plitt 1976)** with its calibration factor kP. Try: from
the flow, the circulating load is **225.9 %** (instead of 238.5 %) and the cyclones need 6.581 m of head. With a
fixed head, the Overview says how much head Plitt's pressure equation would need (7.04 m for the default).

**Builder.** Build your own plant: the **Feed** table, the **units** table (name and type from the unit
library: splitter, sump, screen, hydrocyclones, crushers, ball mill, dense-medium separator, flotation
bank, thickener, magnetic drum, jig, spiral concentrator, shaking table, and more), **Unit to edit** for a unit's parameters, and the
**connections** (to a unit, or "product: <name>"). **Start from template** copies a template in. Press
**Check** for a list of problems in plain words, then **Solve**. **Save flowsheet (JSON)** and **Open
flowsheet (JSON)** keep the plant as a file. A feed's source **Mineral feed (Attock data)** opens the mineral
feed: the Attock sieve analysis, XRF and minerals, each mineral's density and share (in %, g/t or from the XRF),
and **Sink-float by size class** for the Task 6 results. Under **View**, **Canvas** lets you drag units, draw a
connection between two units or delete one with a right-click.

![Flowsheet builder](screenshots/flowsheet_builder.png)

**Results tabs.**
- **Overview** - cards (product rate, circulating load, product P80, specific energy, balance error), the
  plant KPI table and **Run what-if** (circulating load and P80 against the fresh feed rate).
- **Diagram** - the flowsheet; dashed arrows are tear streams, amber arrows are on a recycle loop. Click a
  stream or a unit, or choose it under **Stream to inspect**, to open the **stream inspector**: its cards,
  size curve and particle types, with **Use as feed in other tools** and **Add stream to report**. Try:
  the cyclone underflow of the grinding circuit carries **389.2 t/h** of solids at 87.5 % solids.
- **Sankey** - the flows of solids, water or a metal as bands whose width is the flow.
- **Streams** - every stream in one table, with an Excel download. For a feed of several minerals,
  **Mineral tracking** gives each chosen mineral's t/h, grade (% or g/t) and recovery in every stream and
  checks its balance around every unit. Try: in the Attock template, gold is 0.5 g/t in the fresh feed.
- **Water balance** - water in (feeds, water added at sumps) and out (products). Try: 40.8 t/h in the feed
  plus 176.8 t/h added at the sump = 217.6 t/h out.
- **Convergence** - the change at each pass of the solver (the grinding circuit settles in 103 passes).

![Diagram with the stream inspector](screenshots/flowsheet_diagram.png)

---

## 5. Mass balance and calibration (Plant)

Models show trends until they are calibrated against plant data (King Sec. 10.2). This page has three
calculations under **Calculation**:

- **Flow reconciliation** - type the measured flows of a survey (t/h) with their standard deviations; the
  least-squares method adjusts them so that every unit balances, and the chi-square test says whether
  the data hold a gross error. Try: the grinding-circuit survey gives **J = 4.175**, below the 95 % value
  7.815 (green), and the fresh feed reconciles to **163.2 t/h** (check MB-1). Type 140 for the cyclone
  overflow to see a red J and a gross-error warning. The **Table** tab gives every reconciled flow with its
  uncertainty: **+- 1 sd**, the **95 % interval** (±1.96 sd) and **sd after / sd before**. Try: the fresh feed is
  163.2 ± 2.266 t/h (95 %: 158.8 to 167.7 t/h), better than the ±3.2 t/h it was measured with, because the node
  balances add information. **Download streams (CSV)** saves the table.
- **Node with assays** - the two-product formula: concentrate ratio, recovery, enrichment. Try: **89.9 %**
  recovery (check MB-2).
- **Cyclone survey and calibration** - press **Load demo survey**: d50c **250.6 µm**, kS **1.903**, kD
  1.043, kL 0.3566 (check CAL-1 shows that a noise-free survey gives the true factors back). Press **Use
  calibrated cyclone**; the Hydrocyclone page and the grinding circuit then offer **Calibrated from
  survey** under the calibration factors.

![Mass balance](screenshots/mass_balance.png)

---

## 6. Projects and the Library (Start)

**Projects.** The **Project** menu in the sidebar holds your whole session in one .benesim file: page
settings, feeds, flowsheets, report items, saved cases and calibrations. **Save project** downloads it,
**Open** reads it back, **New** starts again (after asking), and **Load demo project** opens a worked
example (book feeds, the grinding and crushing templates, the Example 10.2 cyclone and three saved
cases). Buttons, uploads and edited tables are not saved in a project.

**Library.** The **Feeds** tab shows a card for every feed (book feeds teal, stored feeds blue) with its
solids, % solids and D80, and the full table under **Table of all feeds**: press **Preview** on a card for its
size curve, **Export to CSV**, import a CSV file (columns mesh_um, percent_passing),
rename or delete it. Every tool's feed editor and the flowsheet builder can use these feeds. The
**Minerals** tab lists the minerals with density and source; add your own.

![Library](screenshots/library.png)

---

## 7. The Case manager (Evidence)

Press **Save case** on any tool page to keep a named snapshot of its inputs and results. The Case manager
lists the cases of one tool side by side: **Inputs** with the changed values highlighted, **Results** with
the differences, and **Charts** with the size curves overlaid. Rename or delete cases, **Add comparison to
report** or **Download Excel**. Try: after **Load demo project**, compare the 120 and 163.2 t/h grinding
cases: the circulating load differs by **+44.70** points.

![Case manager](screenshots/cases.png)

---

## 7a. Compare with MODSIM (Evidence)

Sets BeneSim's stream results beside MODSIM's for the same plant. Choose the plant (a template, with the
settings of its last run in the Flowsheet studio) and the minerals, press **Download blank form**, copy MODSIM's
stream values into it and upload it. The cards give the streams and values compared, the mean and largest
difference and the share within the agreement limit; **Charts** has the parity chart of the solids, **Table** the
stream matching (editable) and every value compared. docs/MODSIM_MAPPING.md lists every input to set the same
in MODSIM. Try: **Load example** compares the Attock template with its own results rounded to 4 significant
figures: 16 of 16 streams, largest difference 0.04154 %.

---

## 8. The Sensitivity studio (Plant)

The Sensitivity studio studies how a result depends on the inputs, for a tool model, a unit of the
library or a whole flowsheet (**Target**). Four modes:

- **One-way sweep** - one input over a range, with the result as a curve.
- **Two-way map** - two inputs at once, as a contour map (press **Run**; it shows its progress).
- **Tornado** - each input changed by -/+ a step; the bars are sorted by how much the result swings.
- **Goal seek** - the input value that gives a target result.

Try: **Load book example**: Bond's law (Wi 12 kWh/t, F80 10,000 µm) needs a P80 of **100.0 µm** for
10.8 kWh/t (check SENS-1). For the grinding circuit, a sweep of the fresh feed from 120 to 200 t/h gives
circulating loads of 193.7 to 278.8 %. A run the model refuses (for example an overloaded thickener) is
shown as a gap, with the reason in the Table tab.

![Sensitivity studio](screenshots/sensitivity.png)

The flowsheet targets also offer **<stream> solids by volume** of every cyclone underflow and **Water added**.

---

## 8a. The Design study (Plant)

The Design study looks for a cyclone battery for the grinding circuit when the requirements conflict: a finer
product needs a more dilute cyclone feed, which raises the circulating load, the water and the flow; a bigger
spigot thins the underflow but coarsens the product; more cyclones cost money.

- **Settings:** the fresh feed, the lists to study (**Numbers of cyclones**, **Spigot diameters Du (mm)**,
  **Cyclone feed solids (% by mass)**, typed with commas), **Feed head** (fixed, or from the flow with kP), and
  **My design limits** (product P80, underflow solids by volume, circulating load) with their basis.
- **Run** solves the circuit at every combination (about 30 s for 80 points, with a progress bar); a second run
  of the same points shows at once. Changing a limit judges the points again without solving.
- **Results:** cards (points, points that meet my limits, points without a result, the finest product and the
  least water that meet them); **Charts**: product P80 against circulating load, coloured by the underflow solids
  by volume, circles meet my limits, crosses fail (hover for the inputs); **Table**: every point, the rows that
  meet my limits highlighted, with the reasons a point fails, and **Download CSV**.
- **How to use this in your CEP** lists the questions to answer in the report; docs/DESIGN_STUDY.md has the
  tables and charts and empty sections for your conclusion.

Try: **Load book example**, **Run**: 3 of the 80 points meet the default limits (4, 5 or 6 cyclones with an 85 mm
spigot at 62 % solids); switch **Feed head** to **From flow** and run again: 3 points again, but only one of them (6 cyclones, 85 mm, 62 %) is the same.

---

## 9. The Report page (Evidence)

The Report page turns the results you added with **Add to report** into a Word report in the UET CEP
format and an Excel workbook.

1. On each tool, press **Add to report** for the results you want.
2. Open **Evidence > Report**. The page has three numbered steps. In **1 Choose items** the items are
   listed with **Include**, **Up**, **Down** and **Remove**.
3. In **2 Cover details** fill in the cover (course, code, title, supervisor, students, date). The logos are
   taken from assets/uet_logo.png and assets/dept_logo.png unless you upload others or an earlier report.
4. Edit the **Introduction**, **Acknowledgement** and **Abstract** (the abstract is written from the facts;
   **Write the abstract again from the facts** resets it). In **3 Build**, **Planned outline** shows a card
   for each chapter.
5. Press **Build Word report**, then **Download BeneSim_CEP_Report.docx**. When Word asks to update the
   fields, click **Yes**: that fills the table of contents and the lists of figures and tables.
6. **Build Excel workbook** gives a sheet per item and a Checks sheet.

The report has a cover, acknowledgement, abstract, contents, an introduction, one chapter per item (inputs,
results, figures, equations, book comparison), the Book Checks table and the references.
docs/sample_report.docx is a ready example.

![Report page](screenshots/report.png)

---

## 10. The Book checks page (Evidence)

Every comparison between BeneSim and King's printed results in one table. Press **Run all checks**: four
cards, one per status in its colour, show **14 Pass**, **7 Differs explained**, **19 Reference** and **0 Fail**,
and the bar under them reads "40 checks: 14 match King's printed result, 7 differ for a documented reason, 19
are reference values, 0 fail".

- **Pass** - BeneSim agrees with the book within the tolerance.
- **Differs, explained** - BeneSim's value is right, the book's differs, and the note says why (usually a
  slip in the book; Help > Corrections to the printed book lists them).
- **Reference** - the book prints no number; the value was computed for this project and guards the model
  against changes.

Filter by status or tool with the pills, tick a row to read its note (try EX-6.2b), see the donut under **Charts** and
download the Excel file with the notes.

![Book checks](screenshots/book_checks.png)

---

## 11. Troubleshooting

**"Port 8501 is already in use".** BeneSim (or another Streamlit app) is already running. Look for its
browser tab, or close the other terminal window. To run a second copy anyway, start it on another port:
`.venv/Scripts/python.exe -m streamlit run app.py --server.port 8502` and open http://localhost:8502.

**A red message on a page.** An input is outside its allowed range or does not fit the model. The
message names the input and its range in one sentence; open **Details** under it if you want more. Change
the input, or press **Load book example** to start again from a working case. **Reset all** in the sidebar
clears every page.

**An amber message.** The model is used outside the range where King says it is valid (for example
Stokes' law above Rep 1, or an overloaded screen). The numbers are still shown, but treat them with care.

**The app does not open.**
- Check that the terminal window is still open and shows "You can now view your Streamlit app".
- Open http://localhost:8501 in the browser yourself.
- If the terminal says that python or .venv is missing, create the environment again (Section 1, first
  time on a new computer).
- If it shows an error about a package, run `.venv/Scripts/python.exe -m pip install -r requirements.txt`
  again.
- Run the tests (`.venv/Scripts/python.exe -m pytest -q`) to see whether something is broken.

**A page is slow the first time.** The first visit of a page loads its models (up to about 2 s); after
that it is quick.

**The Word report has no logos or shows page 00 in the contents.** Copy the logos to assets/uet_logo.png
and assets/dept_logo.png (or upload them on the Report page), and click Yes when Word asks to update the
fields.

---

## 12. Limits of the models

- **Steady state only.** BeneSim describes a plant at constant conditions; no start-up, surges or control.
- **Trends until calibrated.** As King Sec. 10.2 warns, the models show how a unit responds; they predict
  a real plant only after calibration against plant data (the hydrocyclone has a calibration tool).
- **Valid ranges.** Each model holds only inside the ranges on its page; the page warns outside them.
- **Assumed values** where the book gives none (ore density in Example 10.2, mill speed and slurry for
  Table 10.3, the grinding-circuit fresh feed, the jaw, cone, drum and froth reference cases, the
  flotation rate constants, the demo survey). The Model notes tab of each page names them.
- **Validity limits.** Plitt's water split has no spigot-capacity limit, so the model can send more solids to the
  spigot than can flow out of it; BeneSim says so in red above 64 % solids by volume (physics) and in amber above
  55 % (engineering judgement - adjustable). A real cyclone ropes long before the model shows it.
- **Not modelled:** the ball-mill product model is unconfirmed (book pages missing from our PDF); crusher
  capacity tables; froth drainage; flotation entrainment; size effects in the jig.

---

## 13. Screenshots to take

The pictures in this guide and in README.md are placeholders. Take them yourself:

1. Start BeneSim, set the browser zoom to 100 % and the theme to Light.
2. Open the page, press **Load book example** (or the action named below).
3. Press **Win+Shift+S**, choose the window or a rectangle, and click the picture that appears at the
   bottom right of the screen; in the Snipping Tool press the save icon (Ctrl+S).
4. Save it in the folder **docs/screenshots/** (create it once) under the file name below, as PNG.

| File name | Page and what to show |
|---|---|
| home.png | Home with the four cards and the tool cards |
| page_layout.png | Vibrating screen with its example: whole page (header, settings, cards, tabs, actions, status line) |
| size_analysis.png | Size analysis, Charts tab |
| liberation.png | Liberation, Liberation spectrum, Charts tab |
| settling.png | Settling velocity, Charts tab |
| screen.png | Vibrating screen, Imperial units on, Charts tab |
| hydrocyclone.png | Hydrocyclone, Charts tab with the partition curves and the drawing |
| crushers.png | Crushers, cone crusher, Charts tab |
| grinding.png | Grinding mill, Mill power, Charts tab |
| dense_medium.png | Dense-medium separation, Charts tab |
| jig.png | Jig stratification, Charts tab |
| magnetic.png | Magnetic separation, Drum separator, Charts tab |
| flotation.png | Flotation, bank of cells, Charts tab |
| froth.png | Bubbles and froth, Froth, Charts tab |
| dewatering.png | Thickening and filtration, thickener, Charts tab |
| flowsheet_overview.png | Flowsheet studio, grinding circuit, Overview tab |
| flowsheet_diagram.png | Flowsheet studio, Diagram tab with the cyclone underflow in the stream inspector |
| flowsheet_builder.png | Flowsheet studio, Builder tab after Solve |
| mass_balance.png | Mass balance, Cyclone survey and calibration after Load demo survey |
| library.png | Library, Feeds tab after Load demo project |
| cases.png | Case manager after Load demo project |
| sensitivity.png | Sensitivity studio, Goal seek with its example |
| report.png | Report page with two items |
| book_checks.png | Book checks after Run all checks |

README.md uses home.png, hydrocyclone.png, flowsheet_diagram.png and book_checks.png from the same folder.
