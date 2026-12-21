"""BeneSim visual check: start the app, open every page, press "Load book example", and save
screenshots, so the interface can be reviewed by looking at real pages.

Usage (from the project folder, with the project environment):
    .venv/Scripts/python.exe tools/ui_screens.py                 all pages, 3 widths, light
    .venv/Scripts/python.exe tools/ui_screens.py --dark          the same in dark mode
    .venv/Scripts/python.exe tools/ui_screens.py --phone         all pages at 390 x 844
    .venv/Scripts/python.exe tools/ui_screens.py --guide         docs/screenshots/<name>.png for USER_GUIDE.md
    .venv/Scripts/python.exe tools/ui_screens.py --pages home,hydrocyclone --widths 1366
    .venv/Scripts/python.exe tools/ui_screens.py --widths 1366 --height 3200    tall shots: the charts too
    .venv/Scripts/python.exe tools/ui_screens.py --pages flowsheet --select "Template=King Fig. 10.1 (splitters)" --tab Diagram

Needs Playwright in the project environment (a development tool, NOT in requirements.txt):
    .venv/Scripts/python.exe -m pip install playwright
It drives the Microsoft Edge that comes with Windows (channel "msedge"), so no browser download
is needed. Screenshots go to docs/ui_review/ (or docs/screenshots/ with --guide).
"""

from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZES = {1366: 768, 1536: 864, 1920: 1080}
# USER_GUIDE.md names that are not simply the page file name
# Pages without a book example: the button that fills them for a screenshot
PREPARE = {"book_checks": "Run all checks", "cases": "Load demo project", "library": "Load demo project",
           "modsim_compare": "Load example",
           "report": "Load demo project"}
RUN_AFTER = {"design_study"}  # pages whose results wait for their Run button (P26)
GUIDE_EXTRA = {"page_layout": ("hydrocyclone", None), "flowsheet_overview": ("flowsheet", None),
               "flowsheet_diagram": ("flowsheet", "Diagram"), "flowsheet_builder": ("flowsheet", "Builder")}


def free_port() -> int:
    """A free TCP port on this computer."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(port: int) -> subprocess.Popen:
    """Start BeneSim headless on `port` and wait until it answers (at most 60 s)."""
    cmd = [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true",
           "--server.port", str(port), "--browser.gatherUsageStats", "false"]
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1)
            return proc
        except OSError:
            time.sleep(0.5)
    proc.kill()
    raise SystemExit("The app did not start within 60 s.")


def settle(page, extra: float = 1.5) -> None:
    """Wait until the page shows its title and Streamlit has finished running it, then a little
    longer for charts. (The "running" widget may not have appeared yet when this starts, so waiting
    only for it to go can photograph the loading skeleton.)"""
    for selector, state, wait in (('[data-testid="stMain"] h1', "visible", 60000),
                                  ('[data-testid="stStatusWidget"]', "attached", 2000),  # a run just started
                                  ('[data-testid="stStatusWidget"]', "detached", 60000)):
        try:
            page.wait_for_selector(selector, state=state, timeout=wait)
        except Exception:
            pass
    time.sleep(extra)


def choose(page, label: str, option: str) -> None:
    """Pick `option` in the select box whose label is `label` and wait for the page to rerun."""
    page.locator('[data-testid="stSelectbox"]').filter(has_text=label).first.click()
    page.get_by_role("option", name=option, exact=True).first.click()
    settle(page)


def slug(text: str) -> str:
    """A file-name part from a label, e.g. "King Fig. 10.1 (splitters)" -> "king_fig_10_1_splitters"."""
    return "_".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def page_names() -> list[str]:
    """URL names of the pages in ui/registry.py ("home" for the default page)."""
    sys.path.insert(0, str(ROOT))
    from ui.registry import existing_pages
    return ["home" if p.default else p.path.stem for p in existing_pages()]


def launch(playwright, browser_path: str | None):
    """Edge on Windows; Chrome or a given browser executable otherwise."""
    if browser_path:
        return playwright.chromium.launch(executable_path=browser_path)
    for channel in ("msedge", "chrome"):
        try:
            return playwright.chromium.launch(channel=channel)
        except Exception:
            continue
    return playwright.chromium.launch()


def shoot(args: argparse.Namespace) -> None:
    """Take the screenshots described by the command-line arguments."""
    from playwright.sync_api import sync_playwright
    names = args.pages.split(",") if args.pages else page_names()
    out = ROOT / "docs" / ("screenshots" if args.guide else "ui_review")
    out.mkdir(parents=True, exist_ok=True)
    port = free_port()
    proc = start_app(port)
    jobs = []
    if args.guide:
        jobs = [(n, n, None) for n in names] + [(k, v[0], v[1]) for k, v in GUIDE_EXTRA.items()]
    try:
        with sync_playwright() as p:
            browser = launch(p, args.browser_path)
            scheme = "dark" if args.dark else "light"
            sizes = [(390, 844)] if args.phone else [(w, args.height or SIZES.get(w, 1080)) for w in args.widths]
            for width, height in sizes:
                # Every page.goto starts a new Streamlit session, which would replay the starting
                # animation; "reduced motion" leaves it out (and the entrance effects) but changes
                # nothing else on the page.
                ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme,
                                          reduced_motion="reduce")
                page = ctx.new_page()
                todo = jobs or [(n, n, None) for n in names]
                for label, name, tab in todo:
                    page.goto(f"http://127.0.0.1:{port}/" + ("" if name == "home" else name))
                    page.wait_for_selector('[data-testid="stApp"]', timeout=60000)
                    settle(page, 3.0 if name == todo[0][1] else 2.0)  # the first page warms up the server
                    button = page.get_by_role("button", name=PREPARE.get(name, "Load book example"))
                    if button.count():
                        try:
                            button.first.click(timeout=5000)
                            settle(page)
                            page.mouse.move(2, 2)  # no tooltip of the pressed button in the picture
                            page.wait_for_selector('[data-testid="stToast"]', state="detached", timeout=9000)
                        except Exception:
                            print(f"  {label}: could not press {PREPARE.get(name, 'Load book example')} (something covers it)")
                    if name in RUN_AFTER:
                        page.get_by_role("button", name="Run", exact=True).first.click(timeout=5000)
                        page.wait_for_selector('[data-testid="stMetric"]', timeout=180000)
                        settle(page)
                        page.mouse.move(2, 2)
                        page.locator('[data-testid="stMain"] h1').first.evaluate("e => e.scrollIntoView({block: 'start'})")
                        time.sleep(0.5)
                    for choice in args.select:
                        choose(page, *choice.split("=", 1))
                    tab = tab or args.tab
                    if tab:
                        page.get_by_role("tab", name=tab).first.click()
                        settle(page, 1.0)
                        if args.tab:  # bring the chosen tab to the top of the screen
                            page.get_by_role("tab", name=tab).first.evaluate("e => e.scrollIntoView({block: 'start'})")
                            time.sleep(0.5)
                    if args.scroll:  # bring a panel lower on the page to the top of the screen
                        page.get_by_text(args.scroll, exact=True).first.evaluate("e => e.scrollIntoView({block: 'start'})")
                        time.sleep(0.5)
                    label += "".join("_" + slug(part) for part in [*(c.split("=", 1)[1] for c in args.select), args.tab,
                                                                    args.scroll] if part)
                    tall = f"_h{height}" if args.height else ""
                    file = out / (f"{label}.png" if args.guide else f"{label}_{width}{tall}_{scheme}.png")
                    page.screenshot(path=str(file), full_page=False)
                    errors = page.locator('[data-testid="stException"]').count()
                    print(f"{file.relative_to(ROOT)}" + (f"  ({errors} error box(es) on the page)" if errors else ""))
                ctx.close()
            browser.close()
    finally:
        proc.terminate()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pages", default="", help="comma-separated page names (default: all)")
    parser.add_argument("--widths", type=lambda s: [int(w) for w in s.split(",")], default=[1366, 1536, 1920])
    parser.add_argument("--dark", action="store_true", help="dark colour scheme")
    parser.add_argument("--phone", action="store_true", help="390 x 844 phone screen")
    parser.add_argument("--height", type=int, default=0,
                        help="window height in px, e.g. 3200 to see the charts under the fold (added to the file name)")
    parser.add_argument("--guide", action="store_true", help="1920 x 1080 shots named for USER_GUIDE.md")
    parser.add_argument("--browser-path", default=None, help="path of a Chromium-based browser (optional)")
    parser.add_argument("--select", action="append", default=[], metavar="LABEL=OPTION",
                        help='pick an option of a select box after loading the example, e.g. "Template=King Fig. '
                             '10.1 (splitters)" (may be given more than once; added to the file name)')
    parser.add_argument("--tab", default="", help="open this tab and scroll it to the top (added to the file name)")
    parser.add_argument("--scroll", default="", help="scroll the element with this exact text to the top "
                                                     "(added to the file name)")
    args = parser.parse_args()
    if args.guide:
        args.widths = [1920]
    shoot(args)


if __name__ == "__main__":
    main()
