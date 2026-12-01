# BeneSim - rules for Claude

## PROJECT
BeneSim simulates mineral processing unit operations with the models in King (2012),
with the look and workflow of professional simulators. The owner is a student: explain
simply, build one module per prompt, keep the code short, readable and typed, with a
docstring on every public function.

Kit files - keep them exactly as they are: prompts/, kit_assets/, AUTOPILOT.md,
SETUP.md, ORDER.txt, README_FIRST.txt, run_all.ps1.

## COMMANDS (use forward slashes; they work in PowerShell and Git Bash)
- tests = `.venv/Scripts/python.exe -m pytest -q`
- app   = `.venv/Scripts/python.exe -m streamlit run app.py`
- install a package = `.venv/Scripts/python.exe -m pip install <name>`, then pin it in
  requirements.txt

## LAYOUT
- models/ = engineering only (numpy, scipy, pandas, networkx; never streamlit or plotly)
- reports/ = Word and Excel report building (python-docx, matplotlib, openpyxl; never
  streamlit)
- ui/ = shared page parts and the design system
- app_pages/ = one file per page; ui/registry.py lists every page for the navigation
  and the Home tool cards
- data/ = book tables as CSV; assets/ = logo files; tests/ = one test file per model file

## MODEL RULES
1. Never invent an equation, a constant or an expected value. Formulas come from my
   prompt, which quotes King's equation numbers. If something is missing or looks
   wrong, stop and ask me.
2. Our PDF of the book has lost minus signs and decimal points. Never copy numbers from
   a PDF. Use only the numbers given in my prompts.
3. Every function that implements a book equation cites it in its docstring, for example
   "King (2012) Eq. 4.43", and gives the unit of every argument.
4. Units: flows in t/h, stream sizes in um, densities in t/m3, unless a docstring says
   kg/m3 or SI. Convert only at inputs and outputs.
5. Size classes run from coarse to fine. Class i lies between mesh i and mesh i+1; the
   last class is everything finer than the smallest mesh.
6. A Stream carries solids by size class AND particle type. A unit that acts on size
   only (screen, crusher, mill) applies the same split or size change to every particle
   type.
7. Bad input raises ValueError with a message a student understands, naming the input
   and its allowed range.
8. Never rename or remove an existing public function. Never change a test's expected
   value to make it pass: if a book check fails, show me both numbers and stop.

## PAGE RULES
- Every tool page is built from ui/layout.py in this order: page_header; two columns
  (settings panel on the left, about a third of the width; results on the right);
  kpi_row; result_tabs; page_actions; status_footer. Pages read inputs, call models and
  show results. No formulas inside pages.
- Settings start with the "Load book example" button, then inputs grouped in sections
  (Feed, Equipment, Operating conditions, Model). Every input has its unit in the label,
  for example "Feed rate (t/h)", a help text, and sensible min, max and step. Widget
  keys start with the page name, so one page can be reset alone.
- Results: 3 to 5 cards with units; tabs Charts, Table, Equations, Model notes, Book
  check. Model notes only restate what my prompt says: the model's name and King
  section, its assumptions and its limits. No new claims.
- page_actions gives every tool page "Add to report", "Save case" and "Download Excel".
- Pages update live when a calculation takes under about half a second; slower work runs
  on a primary "Run" button inside st.status, with results cached (st.cache_data) where
  the inputs are hashable.

## DESIGN RULES
- Colours only from ui/theme.py, never hex codes in pages. Stream colours: feed slate
  #64748B, first product teal #0F766E, second product amber #D97706, third product blue
  #2563EB, extra series violet #7C3AED; recycle streams amber and dashed.
- The interface shows units with proper symbols (the micro sign in um, superscripts in
  m3 and m3/h, the degree sign); code keeps plain names such as um.
- Every number goes through ui/format.py: 4 significant figures by default, thousands
  separators, percentages with 1 decimal.
- CSS lives only in ui/benesim.css (loaded by ui/style.py, at most 250 lines) and the
  animation CSS in ui/motion.py; no raw HTML or CSS in pages. Never put the character "<"
  anywhere in the CSS, not even in a comment (Streamlit then drops the whole style block).
  Selectors: data-testid attributes, ARIA role and state attributes, and st-key-KEY
  classes of keyed containers only; never hashed class names (st-emotion-cache-..., css-...).
- Colours that must work in light and dark mode are rgba tints; fixed colours only on
  surfaces that are always dark (sidebar, Home hero). Text contrast at least 4.5:1.
- Fonts (Inter) are served by the app from static/fonts; no web fonts or CDN files.
- Use the parts of ui/layout.py (kpi_row, kpi_grid, status_cards, answer_card, info_card,
  step_card, empty_state); docs/DESIGN.md lists them with their keys.
- After every interface change, run tools/ui_screens.py for the pages you changed and look
  at the screenshots (light, dark and phone where it matters).
- No emojis; Material icons only (":material/name:"). If an icon name is rejected, choose
  another.
- Every chart goes through ui/charts.py: a title, axis titles with units, legend at the
  top (under the title), the fixed stream colours, log axes for particle sizes, a category
  axis for text labels, no axis "hoverformat", 420 px (what-if 320 px), and
  st.plotly_chart(fig, theme="streamlit") so it follows light and dark mode.
- Messages: st.error for bad input (one plain sentence, details in a closed expander),
  st.warning for model validity limits, st.info for notes, st.toast for confirmations.
  Never show a traceback to the user.
- Every page must look right at 1366 x 768 and on a projector at 125 % zoom, and must
  work without internet.
- Streamlit 1.67 is installed: use width="stretch"/"content", never the deprecated
  use_container_width.

## DONE CHECKLIST (at the end of every prompt)
1. Run the tests -> everything passes. Show me the last line.
2. New book checks are registered in models/checks.py.
3. Run the AppTest smoke test of every new page with its example loaded. When I am
   watching (not autopilot), also start the app so I can look at the page.
4. docs/PROGRESS.md updated: prompt ticked, date, number of tests, open points.
5. Tell me in five plain sentences what you built and how I can try it.
6. git add -A, then git commit -m "P<two-digit number>: <what was built>"
