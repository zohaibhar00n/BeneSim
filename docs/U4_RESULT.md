# U4 - publishing v1.1 and v1.2 (result)

Run unattended on 2026-12-02 (run_all.ps1 -Only P26,U4). The details of each step are in
docs/plans/U4.md; the choices taken without you are items 309-313 of docs/QUESTIONS.md.

**Did it work?** If docs/done/U4.done exists, `git push origin main` and `git push origin --tags`
both worked and GitHub has the release. If docs/done/U4.blocked exists instead, nothing more was
sent; that file holds the error and the two commands to run yourself in the VS Code terminal.
To see it for yourself: `git status` says "up to date with 'origin/main'" after a good push.

## What was checked before publishing
- **Where we are.** Branch main (the branch the cloud app uses), remote origin =
  https://github.com/zohaibhar00n/BeneSim.git. GitHub was at P24 (e95c512) without any tag; the
  computer was 12 commits ahead (P25 and P26). The only loose file was docs/done/P26.done, P26's
  finish marker; P26 itself was committed, and no docs/done/*.blocked file existed.
- **Tests.** The full test suite passed: `1280 passed` (second run). The first run gave
  `1 failed, 1279 passed`: tests/test_project.py::test_saved_project_opens_again_unchanged saves the
  demo project twice and compares, and the two saves fell on either side of a clock second
  (meta "modified" 09:27:59 against 09:28:00, because ui/project.meta() stamps the time of each
  save); every other part of the project was identical. The test was not changed (item 314).
- **requirements.txt.** Every package the app imports from app.py, app_pages/, ui/, models/ and
  reports/ is listed with an exact version: streamlit, plotly, numpy, scipy, pandas, openpyxl,
  networkx, matplotlib, pillow (imported as PIL) and streamlit-flow-component; python-docx is
  listed too. playwright, ruff and pytest-cov are not listed. pytest stays (item 310).
- **Fonts.** .streamlit/config.toml has `[server] enableStaticServing = true`, and git tracks the
  six .woff2 files and Inter-LICENSE.txt in static/fonts.
- **Size.** No tracked file is over 10 MB; the largest is docs/sample_report.docx (2.1 MB).
- **Secrets.** Searched every tracked file for: file names .env, secrets.toml, *.pem, *.key, *.p12,
  *.pfx, id_rsa, id_ed25519, .netrc, "credential" and "token"; GitHub, OpenAI, Anthropic, AWS,
  Google and Slack key patterns and private-key blocks; assignments of password, passwd, secret,
  api_key, access_token and auth_token; e-mail addresses. Nothing secret was found. The one e-mail
  address is your student address in docs/SETUP_REPORT.md, which is also the author address of
  every commit (item 313).
- **.gitignore.** Has .venv/, __pycache__/, .pytest_cache/, logs/ and docs/ui_review/; .vscode/ was
  added, and .vscode/settings.json was taken out of git with `git rm --cached` (it stays on disk).
- **AI build kit.** Kept where it is, as the unattended rule says; docs/RELEASES.md says you can
  still move it into development/.

## What was published
- docs/RELEASES.md: v1.2 (validity limits, uncertainty of reconciled flows, cyclone head from the
  flow, Design study page) and v1.1 (BeneSim 2.0 interface), published together.
- Commit "Release v1.2: ...", then `git push origin main` and `git push origin --tags` (sends v1.0,
  v1.1 and v1.2; the tags already existed, so none was made).

## What to do next
a) Open the app's address (the link you chose on share.streamlit.io; it is not written in the
   repository). Community Cloud normally updates the app by itself a few moments after the push.
   Press Ctrl+F5 to reload without the browser cache.
b) If it still shows the old version after 5 minutes: open share.streamlit.io, click the three
   dots next to the app and choose Reboot. Changes in files other than app.py sometimes need this.
c) If the app shows an error or "Oh no": click "Manage app" at the bottom right of the app and
   read the log. The usual cause is a package version that does not exist for the cloud's Python
   version. The Python version cannot be changed on a deployed app: delete the app and deploy it
   again with the same address, choosing the Python version under "Advanced settings". (Your
   computer uses Python 3.14; requirements.txt is pinned to the versions tested with it.)
d) Check on the live app: Home shows the dark hero; every page in the navigation opens; Load book
   example works on two tool pages; the fonts look like Inter (not Times); dark mode (Settings in
   the app menu) looks right; it works on a phone.
