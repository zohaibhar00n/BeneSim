# Running the Attock plant the same way in MODSIM and BeneSim

Two simulators give the same numbers only when they get the same inputs. This sheet lists every input of BeneSim's
template **Attock placer sand (wet gravity plant)** (Flowsheet studio) so the MODSIM run can be set up to match.
Then the page **Compare with MODSIM** sets the two stream tables side by side.

The MODSIM column is for you to fill in from your MODSIM screens. It is left empty here because MODSIM is not
installed on this computer and its manual could not be read, so no MODSIM setting is guessed. One thing is known
from King's MODSIM training note on separators (mineraltech.com/MODSIM/ModsimTraining/Module4/ManuSeps.pdf): MODSIM's
gravity separators use King's generalized partition (Gottfried-Jacobsen) method. That is the method of BeneSim's
spiral and shaking-table units (King Sec. 7.2, Table 7.1, Eq. 7.6, 7.8, 7.53-7.54).

## 1. Feed

| Input | BeneSim | MODSIM (fill in) |
|---|---|---|
| Solids | 41.67 t/h (1000 t/d) | |
| Water | 166.7 t/h (20 % solids by mass) | |
| Size classes | 13: top 1.414 mm (assumed), meshes 1.000, 0.894, 0.710, 0.590, 0.420, 0.295, 0.219, 0.149, 0.125, 0.106, 0.100, 0.075 mm, then the pan | |
| Size distribution | instructor's sieve analysis, data/attock/sieve.csv | |
| Particle types | 8: quartz and feldspar 2.65, other heavies 3.2, garnet 4.25, magnetite 5.18, ilmenite 4.7, zircon 4.68, monazite 5.15, gold 19.3 t/m3 | |
| Shares of the solids | quartz rest, other heavies 2.0 %, garnet 0.2 %, magnetite 0.5195 %, ilmenite 0.1964 %, zircon 0.00506 %, monazite 0.10 %, gold 0.5 g/t; the same in every size class | |

## 2. Units

| Unit | BeneSim model and settings | MODSIM model and settings (fill in) |
|---|---|---|
| Scalping screen | Karra screen (King Sec. 4.2): 1.0 mm aperture, 0.5 mm wire, 15 deg, 3.0 m x 1.5 m, wet, bulk density 1,600 kg/m3, top deck | |
| Desliming cyclone | Simple cyclone, Rosin-Rammler partition (King Eq. 4.146-4.160): d50c 75 um, sharpness 0.5, bypass 0.15 (water and fines to the underflow) | |
| Spiral sump | Water to 30 % solids by mass | |
| Rougher spiral | Partition method: rho50 3.0 t/m3, Ic 0.10, curve form 3, no size effect, concentrate 40 % solids | |
| Cleaner spiral | Partition method: rho50 3.5 t/m3, Ic 0.08, curve form 3, no size effect, concentrate 40 % solids; tailing back to the sump | |
| LIMS | Drum separator (King Sec. 8.3): drum radius 0.3 m, pole pitch 0.2 rad, field at the drum surface 80,000 A/m, drum speed 45 rpm, tailing splitter angle 20 deg, volume susceptibility of magnetite 3.0 | |
| Shaking table | Partition method: rho50 10 t/m3, Ic 0.05, curve form 3, King Table 7.5 shaking-table size effect, concentrate 50 % solids | |

All settings except the feed are design choices or placeholders (docs/QUESTIONS.md, items 327-331). When the lab
tests or MODSIM give better values, set the same values in both programs.

## 3. Solver

| Input | BeneSim | MODSIM (fill in) |
|---|---|---|
| Tear stream | spiral feed (chosen automatically) | |
| Convergence | largest relative change of a tear-stream flow below 1e-10, at most 500 passes in the Flowsheet studio | |

## 4. Comparing the results

1. In MODSIM, solve the plant and open its stream report.
2. In BeneSim, open **Compare with MODSIM**, choose the plant and the minerals, and press **Download blank form**.
3. Copy MODSIM's values into the form, one row per stream, using BeneSim's column names. Leave a cell empty where
   MODSIM gives no value.
4. Upload the form. Check the stream matching in the **Table** tab, then read the cards and the parity chart.
   **Add to report** puts the comparison into the Word report.
