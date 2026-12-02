# Viva preparation: likely questions and short answers

Every number below was computed with BeneSim (the same functions the pages use) on 2 December 2026; check
them on the pages named in brackets before the viva. Learn the answers, then answer in your own words.

## a) Why does Example 10.2 differ from King by about 1.4 %?

(Book checks page, check **EX-10.2**; Hydrocyclone page with **Load book example**.)
King prints an underflow of **254.8 t/h at 82.9 % solids** for the three cyclones fed 417.96 t/h (Fig. 10.7);
BeneSim gives **258.5 t/h at 83.2 %**, 1.44 % more. The book does not give the ore density, so BeneSim
assumes **3,500 kg/m³**. That density sets the solids volume fraction of the feed (φ = 0.366), and φ enters
Plitt's volume split S, the cut size d50c and the water split. A different density gives a different
underflow. The check is marked "Differs, explained" with this note; it is within its 3 % tolerance.

## b) What is the difference between d50 and d50c, and what is the bypass Rf?

(Hydrocyclone page, Example 10.2.)
- The **actual partition curve** c(d) is the fraction of each size that goes to the underflow. Part of the feed
  goes to the underflow without being classified at all, carried by the water: that fraction is the bypass.
  In Plitt's model the bypass equals **Rf**, the fraction of the feed water that goes to the underflow:
  **Rf = 25.3 %** for Example 10.2.
- The **corrected curve** e(x) is what is left after removing the bypass: c = Rf + (1 − Rf) e. Its 50 % size is
  the **corrected cut size d50c = 243.7 µm** (King Eq. 4.168), with sharpness λ = 0.7631 (SI = d25/d75 = 0.1274).
- **d50** is the 50 % size of the actual curve. Because the bypass already sends 25.3 % of every size to the
  underflow, d50 is much finer: **119.0 µm** here.

## c) Why does the circulating load rise when the spigot gets bigger?

(Flowsheet studio, grinding template, change the cyclones' Du.)
In Plitt's volume split S the spigot enters as (Du/Do)^3.31 (King Eq. 4.161), so a bigger spigot sends much more
of the slurry volume, and with it more water, to the underflow. The water carries unclassified solids of every
size with it (the bypass Rf), so more solids return to the mill:

| Spigot Du | Water to underflow Rf | Circulating load | Underflow (% by volume) | Product P80 |
|---|---|---|---|---|
| 76 mm | 20.3 % | 238.5 % | 66.7 % | 400.4 µm |
| 85 mm | 32.5 % | 305.0 % | 57.2 % | 419.7 µm |
| 100 mm | 50.7 % | 455.0 % | 48.3 % | 452.6 µm |

The underflow gets thinner (less risk of roping), but the classification gets less sharp (λ falls from 0.73
to 0.47) and the product gets coarser.

## d) The reconciliation gives J = 4.18 against 7.81: what does that mean? Why 3 degrees of freedom? What does "+- 2.27 t/h" on the fresh feed mean?

(Mass balance page, Flow reconciliation, Load book example.)
- The survey flows (160, 395, 560, 380, 166 t/h, σ 2 %) do not balance exactly. Least squares adjusts them as
  little as possible, weighted by their σ, until every node balances. **J = 4.175** is the weighted sum of
  squares of the node imbalances, rᵀ(AVAᵀ)⁻¹r.
- If the measurements have only random errors of the given σ, J follows a chi-square distribution with one
  degree of freedom per independent node balance. The grinding circuit has **3 nodes** (sump, cyclones, mill),
  so 3 degrees of freedom; the 95 % value of χ² with 3 degrees of freedom is **7.815**. J is below it, so the
  data pass: no gross error. (With the overflow typed as 140 t/h, J = 27.63 and the test fails.)
- The fresh feed reconciles to **163.2 t/h** with a standard deviation of **2.266 t/h** (the "+- 1 sd" column,
  about ± 2.27 t/h); its 95 % interval is 158.8 to 167.7 t/h. It was measured to ± 3.2 t/h (2 % of 160): the
  node balances add information, so every reconciled flow is known more precisely than it was measured. The
  standard deviations come from V̂ = V − VAᵀ(AVAᵀ)⁻¹AV (Narasimhan and Jordache, 2000).

## e) Is 87.5 % solids by mass in the underflow plausible?

(Flowsheet studio, grinding template: the red message in the Overview.)
No. With ore of 3.5 t/m³, 87.5 % solids by mass is **66.7 % solids by volume**. Random close packing of equal
spheres is about 64 % by volume; a wide size distribution packs somewhat denser, so this is a plausibility
limit, not a strict impossibility, but the underflow would be almost a packed bed. BeneSim shows it in red
(above 64 %, basis: physics) and warns above 55 % (engineering judgement - adjustable). A real cyclone would
**rope** long before that: the underflow becomes too dense to leave the spigot as a spray and leaves as a rope,
and the cyclone no longer classifies properly. Plitt's model does not include this: its water split has no
spigot-capacity limit, so it can send more solids to the spigot than can flow out of it. A 60 mm spigot even
gives 99.7 % by volume.

## f) Why does a fixed head stop being realistic when you dilute the cyclone feed?

(Design study page, or the Flowsheet studio with the sump target changed.)
In King's model the feed head H is an input (3.81 m in Example 10.2) and does not change with the flow. Diluting
the cyclone feed from 66.9 to 60 % solids raises the circulating load from 238.5 to 434.9 % and the flow to each
of the three cyclones from **143.7 to 277.1 m³/h**. A real cyclone needs much more pressure to pass that flow:
Plitt's pressure equation (Plitt 1976) needs about **7.04 m** of head at 66.9 % and **23.91 m** at 60 %, while
the model still uses 3.81 m. With **Feed head: From flow** BeneSim takes the head from the flow instead.

## g) Which design did the study suggest, and what are its costs?

(Design study page; docs/DESIGN_STUDY.md.)

my answer:

Numbers to quote (default limits: P80 at most 400 µm, underflow at most 55 % by volume, circulating load at
most 400 %; 3 of 80 points meet them in each head mode):

| Head | Cyclones | Du | Feed solids | CL | Underflow (vol) | P80 | Water added | Head (used / Plitt needs) |
|---|---|---|---|---|---|---|---|---|
| fixed | 4 | 85 mm | 62 % | 395.2 % | 53.37 % | 391.6 µm | 293.5 t/h | 3.81 / 10.63 m |
| fixed | 5 | 85 mm | 62 % | 372.1 % | 52.71 % | 393.1 µm | 275.8 t/h | 3.81 / 6.563 m |
| fixed | 6 | 85 mm | 62 % | 353.6 % | 52.13 % | 394.8 µm | 261.5 t/h | 3.81 / 4.418 m |
| from flow | 5 | 90 mm | 62 % | 394.0 % | 51.83 % | 393.9 µm | 282.6 t/h | 6.94 m |
| from flow | 6 | 85 mm | 60 % | 395.6 % | 53.49 % | 376.0 µm | 338.0 t/h | 5.824 m |
| from flow | 6 | 85 mm | 62 % | 349.0 % | 52.85 % | 392.5 µm | 263.1 t/h | 4.339 m |

King's base case (3 cyclones, 76 mm, 66.9 %) uses 176.9 t/h of water but fails: its underflow is 66.67 % by
volume and its P80 400.4 µm.

## h) Why is the ball-mill model marked unconfirmed, and what did you do about it?

King's pages 202-252 (the ball-mill chapter) are missing from my PDF, so the equations and constants of the
ball-mill product model (models/mill.py, Part B) could not be checked against the book. The model is kept, with
the label "UNCONFIRMED" in the code, in the unit library and in the report notes, and its check (RG-6.1, P80 of
the Fig. 10.12 mill, 386.7 µm) is a "Reference" value, not a book comparison. I asked for photos of the pages
from a library copy (docs/P26_FOR_ME.md); only rows I confirm will remove the label, and a confirmed difference
becomes a code fix with a test.

## i) What are the limits of the models in BeneSim?

- **Empirical fits:** Plitt's cyclone model, the Karra screen, the crusher and mill models are fits to data; they
  hold inside the ranges they were fitted on, and the pages warn outside them.
- **Steady state:** no start-up, surges or control.
- **Trends until calibrated** (King Sec. 10.2): a real plant needs calibration against survey data (the cyclone
  has a calibration tool).
- **Validity:** Plitt's model has no spigot-capacity limit (no roping); BeneSim flags underflows above 55 and
  64 % by volume and circulating loads above 400 %.
- **Assumed data** where the book gives none (ore density in Example 10.2, the grinding-circuit fresh feed, the
  flotation rate constants and others), listed in each page's Model notes.
- **Not modelled:** entrainment and froth drainage in flotation, size effects in the jig, crusher capacity
  tables; the ball-mill model is unconfirmed.
- **Checks:** 40 book checks: 14 match King's printed result, 7 differ for a documented reason, 19 are reference
  values computed for this project, 0 fail.

## j) What exactly did the AI do and what did you do?

(docs/AI_USE.md, in my own words.)
The AI coding assistant (Claude Code) wrote the code, the tests and most of the documentation, working from
prompts I wrote and ran; they are all in prompts/ (development/ in the hand-in zip). I decided the scope, the
models and their King equations, the tolerances, the answers to the open questions in docs/QUESTIONS.md and the
design-study conclusion. The results were checked by the 40 book checks, the test suite, an independent
reference script for the Prompt 26 equations and an external review. [Say what you would do differently.]
