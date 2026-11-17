# Open choices and questions

Choices taken while building unattended (AUTOPILOT.md rule 6): the simplest safe option,
written down so you can change it.

## P01 - project rules, design system and app shell

1. **Start theme.** Streamlit 1.67 supports both a light and a dark theme table, so both
   are defined. When both exist, Streamlit starts with "Use system setting": on a
   computer in light mode you see the light theme with the dark sidebar. You can switch
   in the app menu (top right) > Settings. There is no option to force light first while
   keeping both themes.
2. **Home hero image.** The hero shows the logo mark (the icon) next to the word
   "BeneSim". The full logo has light text made for the dark sidebar, which would be
   invisible on the white hero.
3. **Logo source.** The logos are drawn by `ui/logo.py`; run
   `.venv/Scripts/python.exe -m ui.logo` to draw them again.
4. **"Reference" status.** A check without a book value is "Reference" only when BeneSim
   is within tolerance of the expected value; otherwise it is "Fail", so a broken model
   cannot hide behind the Reference label.
5. **Tolerances are relative** (0.005 = 0.5 %). If the reference value is 0, the
   absolute difference is used.
6. **settings_panel()** returns two things: the bordered settings box (left third) and
   the results column (right two thirds).
7. **st.page_link** is given `st.Page` objects made by `PageInfo.st_page()` in
   `ui/registry.py`, so home.py also runs on its own in AppTest. Home is tested both on
   its own and through app.py.
8. **Number format.** fmt keeps 4 significant figures including trailing zeros (2.650),
   shows whole numbers (counts) in full, and uses scientific notation below 0.001 and
   from 1e12 (for example 1.000e-06).
9. **fmt_table** returns a pandas Styler: st.dataframe shows the formatted text while the
   numbers stay numbers, so columns still sort correctly.
10. **Excel number formats** show 4 significant figures of each column's largest value.
11. **"Equations implemented"** on Home counts the distinct King equation numbers cited
    ("Eq." or "Eqs.") in the docstrings of models/*.py. A range such as "Eq. 4.30-4.48"
    counts only its two end numbers, so the count never overstates.
12. **King citation.** ui/about.py gives: King, R.P. (2012). Modeling and Simulation of
    Mineral Processing Systems, 2nd ed. Society for Mining, Metallurgy, and Exploration
    (SME), Englewood, Colorado. Please check it against the title page of your copy
    (the editors of the 2nd edition are not named).
13. **Glossary.** The Help glossary uses plain definitions without formulas. Later
    prompts that give an exact definition (for example of the sharpness index) can
    replace them.
14. **Reset all test.** In the real app a click inside the confirmation dialog reruns
    only the dialog. AppTest cannot simulate that, so the test checks that the button
    opens the dialog without clearing anything, and checks reset_all() separately.
15. **Supervisor name** is still "[Supervisor name]" in ui/about.py - fill it in.
