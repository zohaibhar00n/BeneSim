# Design study: the cyclone battery of the grinding circuit

Material for the design chapter of my CEP report. The numbers come from the **Design study** page of BeneSim
(Plant section) with its default values, exported as CSV (docs/design_study/grid_fixed.csv and grid_flow.csv;
refresh them with `.venv/Scripts/python.exe tests/make_design_study.py`). The conclusion at the end is mine to
write.

## 1. The design question

Which cyclone battery (number of cyclones and spigot diameter Du) and which solids content of the cyclone feed
(set by the water added at the sump) give the grinding circuit of King Examples 10.2-10.4 a fine enough product,
without an underflow so dense that the cyclones rope and without a circulating load the mill and the pump cannot
take?

The requirements conflict:

- Diluting the cyclone feed makes the product finer, but raises the circulating load, the water use and the flow
  to the cyclones.
- A bigger spigot thins the underflow (less risk of roping), but makes the product coarser and raises the
  circulating load.
- More cyclones handle the flow at a lower pressure, but cost money.
- A fixed feed head (King) and the head from the flow (Plitt 1976) give different answers.

## 2. Variables and ranges

| Variable | Values studied |
|---|---|
| Number of cyclones | 3, 4, 5, 6 |
| Spigot diameter Du | 76, 85, 90, 95, 100 mm |
| Cyclone feed solids (set at the sump) | 60, 62, 64, 66.9 % by mass |
| Feed head | fixed 3.81 m (King), or from the flow (Plitt 1976, kP 1) |

Everything else is the Flowsheet studio's grinding template: fresh feed 163.2 t/h at 80 % solids (an assumption
for this project, not from the book), ore 3.5 t/m³ (assumed), the cyclones of King Example 10.2 (Dc 0.38 m,
Di 0.100 m, Do 0.152 m, h 1.281 m, kS 2.0, kD 1.0, kL 0.362) and the ball mill of King Fig. 10.12. That is
4 x 5 x 4 = 80 design points in each head mode.

## 3. My design limits and their basis

| Limit | Value | Basis |
|---|---|---|
| Product P80 | at most 400 µm | my design limit |
| Underflow solids by volume | at most 55 % | engineering judgement - adjustable (set it from a roping criterion you can cite or from plant data) |
| Circulating load | at most 400 % | engineering judgement - adjustable |
| Underflow, error level | above 64 % by volume | physics: random close packing of equal spheres is about 0.64 by volume (a wide size distribution packs somewhat denser, so this is a plausibility limit, not an impossibility) |

## 4. Method

Each design point is the grinding circuit solved to convergence by BeneSim's flowsheet engine (sequential modular
method, direct substitution, King Sec. 10.3, tolerance 10⁻¹⁰, at most 2,000 passes). The cyclones are Plitt's
model (King Eq. 4.161-4.176). With a **fixed head** the feed head is King's 3.81 m whatever the flow. With the
**head from the flow** the head comes from the cyclones' own feed with Plitt's pressure equation (L.R. Plitt,
CIM Bulletin 69(776), 1976, as given on the SysCAD help page "Cyclone"):

ΔP = kP · 1.88 Q^1.78 exp(0.0055 Cv) / (Dc^0.37 Di^0.94 h^0.28 (Du² + Do²)^0.87), H = ΔP / (ρpulp g)

with ΔP in kPa, Q in L/min per cyclone, the sizes in cm and Cv the feed solids in % by volume. The study was
run in both head modes. BeneSim's grid was checked against an independent script
(kit_assets/p26/p26_reference.py): all 160 points agree to 1 part in 1,000.

## 5. Results

With my limits, **3 of the 80 points** meet all of them in each head mode.

### Points that meet my limits, fixed head (King, 3.81 m)

| Cyclones (-) | Spigot Du (mm) | Cyclone feed solids (% by mass) | Circulating load (%) | Underflow solids (% by volume) | Product P80 (um) | Water added (t/h) | Flow per cyclone (m3/h) | Feed head used (m) | Head Plitt needs (m, kP 1) |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 85 | 62 | 395.2 | 53.37 | 391.6 | 293.5 | 181.5 | 3.81 | 10.63 |
| 5 | 85 | 62 | 372.1 | 52.71 | 393.1 | 275.8 | 138.5 | 3.81 | 6.563 |
| 6 | 85 | 62 | 353.6 | 52.13 | 394.8 | 261.5 | 110.9 | 3.81 | 4.418 |

### Three cyclones, Du 76 mm, diluting the cyclone feed, fixed head (King, 3.81 m)

| Cyclones (-) | Spigot Du (mm) | Cyclone feed solids (% by mass) | Circulating load (%) | Underflow solids (% by volume) | Product P80 (um) | Water added (t/h) | Flow per cyclone (m3/h) | Feed head used (m) | Head Plitt needs (m, kP 1) | Meets my limits |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 76 | 60 | 434.9 | 64.45 | 357.2 | 429.3 | 277.1 | 3.81 | 23.91 | no |
| 3 | 76 | 62 | 362.1 | 65.44 | 367.1 | 332.3 | 225.9 | 3.81 | 16.36 | no |
| 3 | 76 | 64 | 303.5 | 66.13 | 379 | 257.1 | 186.2 | 3.81 | 11.42 | no |
| 3 | 76 | 66.9 | 238.5 | 66.67 | 400.4 | 176.9 | 143.7 | 3.81 | 7.039 | no |

### Points that meet my limits, head from flow (Plitt 1976, kP 1)

| Cyclones (-) | Spigot Du (mm) | Cyclone feed solids (% by mass) | Circulating load (%) | Underflow solids (% by volume) | Product P80 (um) | Water added (t/h) | Flow per cyclone (m3/h) | Feed head used (m) | Head Plitt needs (m, kP 1) |
|---|---|---|---|---|---|---|---|---|---|
| 5 | 90 | 62 | 394 | 51.83 | 393.9 | 282.6 | 144.9 | 6.94 | 6.94 |
| 6 | 85 | 60 | 395.6 | 53.49 | 376 | 338 | 128.4 | 5.824 | 5.824 |
| 6 | 85 | 62 | 349 | 52.85 | 392.5 | 263.1 | 109.8 | 4.339 | 4.339 |

### Three cyclones, Du 76 mm, diluting the cyclone feed, head from flow (Plitt 1976, kP 1)

| Cyclones (-) | Spigot Du (mm) | Cyclone feed solids (% by mass) | Circulating load (%) | Underflow solids (% by volume) | Product P80 (um) | Water added (t/h) | Flow per cyclone (m3/h) | Feed head used (m) | Head Plitt needs (m, kP 1) | Meets my limits |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 76 | 60 | 459.8 | 88.77 | 328.2 | 541.2 | 290.1 | 25.93 | 25.93 | no |
| 3 | 76 | 62 | 353.4 | 81.51 | 345.2 | 375.4 | 221.7 | 15.82 | 15.82 | no |
| 3 | 76 | 64 | 286.9 | 76.38 | 363.1 | 273 | 178.5 | 10.6 | 10.6 | no |
| 3 | 76 | 66.9 | 225.9 | 71.22 | 392.2 | 179.8 | 138.4 | 6.581 | 6.581 | no |

![Design study, fixed head](design_study/scatter_fixed.png)

*Figure 1. Product P80 against circulating load, fixed head; colour = underflow solids by volume, circles meet
my limits, crosses fail.*

![Design study, head from flow](design_study/scatter_flow.png)

*Figure 2. The same with the head from the flow (Plitt 1976, kP 1).*

## 6. Which design I choose and why

*Which of the points that meet my limits would I build, and what makes it better than the other two?*
*Do the fixed head and the head from the flow agree on it?*
*How close is it to each of my limits, and which limit decides?*




## 7. What it costs (cyclones, water, pump head)

*How many cyclones does it need, against the three of King's example?*
*How much water does the sump add (t/h), and where would that water come from?*
*What feed head (m) and pressure (kPa) does the pump have to deliver at this flow?*




## 8. What I am not sure of (model limits)

*Plitt's equations are empirical fits with no spigot-capacity limit: what does that mean for the underflow
densities in the tables?*
*How much would a different fresh feed size distribution or ore density change the answer?*
*The ball-mill model is still marked unconfirmed (King pp. 202-252): how does that affect the circulating load?*




## 9. What I would measure in the plant to check it

*Which streams would I sample, and for what (flow, % solids, size distribution)?*
*How would I see whether the underflow ropes (discharge shape, underflow density)?*
*Which pressure would I read, and how would I use it to calibrate kP?*



