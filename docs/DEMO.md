# BeneSim - five-minute live demo

## Before the demo (the day before, and again 15 minutes before)
1. Turn Wi-Fi off. BeneSim needs no internet: it runs on this laptop at http://localhost:8501.
2. Double-click `run_app.bat` (or type `.venv/Scripts/python.exe -m streamlit run app.py` in the BeneSim folder).
3. Browser zoom for the projector: 110 % to 125 % (Ctrl and + to zoom in, Ctrl and 0 to go back to 100 %). At 125 %
   the settings column stays on the left; check once that the cards of the Flowsheet studio fit.
4. Theme: menu at the top right > Settings > Light (light is easier to read on a projector).
5. Rehearse the whole script once. The first visit of a page loads its models (up to about 2 s); after the
   rehearsal every page is quick, so do not restart the app between the rehearsal and the demo.
6. Press **Reset all** (bottom of the sidebar, then Reset all in the dialog) so the demo starts clean.
7. Check that **Animations** (bottom of the sidebar) is on, and that Windows' Settings > Accessibility > Visual
   effects > Animation effects is on (otherwise the browser asks BeneSim for no motion and the intro does not show).

## The script (about 5 minutes)

**0. The intro (0:00-0:05)**
- With Home on the screen, click **Replay intro** at the bottom of the sidebar: the hydrocyclone draws itself, the
  coarse amber particles leave through the spigot and the fine teal ones through the vortex finder, then the name
  appears. Say: "BeneSim simulates mineral processing with the models of King (2012)."

**1. Home and the tour (0:05-0:40)**
- Point at the four numbers in the dark band: **16** tools, **154** equations, **9** King chapters and
  **Checks failing: 0 of 40**. Say that the program counts them from its own code. Under the band, read the bar:
  "40 checks: 14 match King's printed result, 7 differ for a documented reason, 19 are reference values, 0 fail".
- Click **Take the tour**: five steps (Home, a tool page, the Flowsheet studio, the Book checks page, the Report).
  Close it with the x.

**2. Hydrocyclone with King Example 10.2 (0:40-1:30)**
- Sidebar: **Classification > Hydrocyclone**. Click **Load book example**.
- Cards: cut size d50c **243.7 µm**, sharpness λ **0.7631**, water to underflow **25.3 %**, underflow **83.2 %**
  solids, overflow **50.8 %** solids. Under the cards: the amber badge "Differs from King Example 10.2 by 1.4 %".
- **Book check** tab: the book gives 254.8 t/h of underflow, BeneSim 258.5 t/h, because the book gives no ore density
  (BeneSim assumes 3,500 kg/m³). **Charts** tab: the partition curves and the cyclone drawn to scale.
- Animated chart: scroll to the end of the **Charts** tab, "Partition curve and product sizes as the spigot diameter
  grows", and press **Play**: 8 Plitt runs with the spigot from 0.05472 m to 0.1490 m. Point at the partition curve
  and the two product size curves moving as the spigot widens; the slider shows the spigot of each frame.
- Click **Add to report**.

**3. The grinding circuit: Sankey and stream inspector (1:30-2:30)**
- Sidebar: **Plant > Flowsheet studio**. Click **Load book example** (the grinding circuit of King Examples 10.2-10.4).
- Overview cards: product **163.2 t/h**, circulating load **238.5 %**, product P80 **400.4 µm**, specific energy
  **3.775 kWh/t**, balance error 6.9 × 10⁻¹¹ (the circuit balances).
- **Sankey** tab: the solids flows; the recycle is amber.
- **Diagram** tab: click the cyclone underflow arrow (or choose "cyclone underflow" under Stream to inspect): solids
  **389.2 t/h**, water **55.60 t/h**, **87.5 %** solids, D80 **1,298 µm**.
- Click **Add to report**. (Optional: **Run what-if** on the Overview tab, about 2 s.)

**4. Cyclone survey calibration (2:30-3:15)**
- Sidebar: **Plant > Mass balance**. Calculation: **Cyclone survey and calibration**. Click **Load demo survey**.
- Cards: U/F **0.6134**, d50c **250.6 µm**, λ **0.7655**, bypass α **0.2593**, water split Rf **0.2383**; Plitt
  factors kS **1.903**, kD **1.043**, kL **0.3566**; RMS **0.354 %** points.
- Click **Use calibrated cyclone**: the Hydrocyclone page and the grinding circuit can now use these factors.

**5. Sensitivity goal seek (3:15-3:50)**
- Sidebar: **Plant > Sensitivity studio**. Click **Load book example**.
- Large card: Bond's law (Wi 12 kWh/t, F80 10,000 µm) needs a product P80 of **100.0 µm** for **10.80 kWh/t**.
  **Charts** tab: the sweep with the target line.

**6. Book checks (3:50-4:20)**
- Sidebar: **Evidence > Book checks**. Click **Run all checks** (about 1 s).
- Cards: **40** checks, **14** Pass, **7** Differs explained, **19** Reference, **0** Fail.
- Filter Status: **Differs, explained**; tick the row **EX-6.2b**: the note says the book multiplies by the filter
  area instead of its square. **Charts** tab: the donut of the statuses.

**7. The Word report (4:20-5:00)**
- Sidebar: **Evidence > Report** (2 items: Hydrocyclone and Flowsheet studio). Click **Build Word report**, then
  the download button, and open the file. In Word click **Yes** when it asks to update the fields (the contents
  page). Show the cover, a results chapter with its figure, and the Book Checks table.

## Backup plan
- **Screen recording**: during the rehearsal, record the full demo with the Windows Snipping Tool (open Snipping
  Tool, choose the video camera "Record", select the browser window, Start; stop when done). Keep the video on the
  laptop desktop and on a USB stick.
- **The Word report** built during the rehearsal: keep it next to the video, so it can be opened even if the app
  does not start.
- If a page misbehaves: press **Reset all**, or open **Project > Load demo project** in the sidebar, which fills
  the pages with a worked case (book feeds, the grinding and crushing templates, the Example 10.2 cyclone and
  three saved cases).
