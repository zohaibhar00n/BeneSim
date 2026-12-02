# How BeneSim was built: use of an AI coding assistant (DRAFT)

> This is a draft written by the assistant for you to rewrite in your own words before the hand-in.
> Keep what is true, change what is not, and add your own experience. Do not hand it in as it is.

## What the assistant did

BeneSim was built with an AI coding assistant (Claude Code, by Anthropic). I wrote a series of prompts, one
per module, and ran them; the assistant then wrote the Python code, the tests and most of the documentation.
The prompts are kept in the folder `prompts/` (and in `development/prompts/` of the hand-in zip), in the order
of `ORDER.txt`, so anyone can see exactly what was asked at each step. Many prompts ran unattended with the
script `run_all.ps1`; the assistant then wrote down every choice it had to make in `docs/QUESTIONS.md` and
every step it took in `docs/plans/`.

## What I decided

- **Scope:** which unit operations to cover (17 tools, 9 chapters of King 2012), the flowsheet studio, the
  mass balance and the report in the UET CEP format.
- **Models:** that every model comes from King (2012) with his equation numbers, and that no equation,
  constant or expected value may be invented. The equations, constants and test values were given in my
  prompts; where the book was unclear, the assistant had to stop and ask.
- **Tolerances:** how close a result must be to King's printed value to count as a match (for example 1 % for
  Example 10.1).
- **My answers in docs/QUESTIONS.md:** the open choices (assumed data such as the ore density of 3,500 kg/m³ in
  Example 10.2, input ranges, corrections to the printed book).
- **The design study:** the design question, my design limits and the conclusion in docs/DESIGN_STUDY.md,
  which I wrote myself. [Write here which design you chose.]

## How the results were checked

- **40 book checks** (models/checks.py, the Book checks page): 14 match King's printed result, 7 differ for
  a documented reason, 19 are reference values computed for this project; none fails.
- **The test suite** (`tests/`, run with `.venv/Scripts/python.exe -m pytest -q`): more than 1,200 tests of the
  models and of every page.
- **An independent reference script** (kit_assets/p26/p26_reference.py) that writes the new equations of
  Prompt 26 separately from the app; the app must reproduce its numbers (for example all 160 points of the
  design study).
- **A review** of the finished app, which rated it 7.8/10 and led to the fixes of Prompt 26 (validity limits,
  uncertainty of the reconciled flows, the cyclone head from the flow, the design study).

## What I would do differently

[Write this yourself. For example: check the book pages myself earlier (the ball-mill pages 202-252 were
missing from my PDF), collect my own lab data for validation, or read every generated module line by line
before going on to the next prompt.]
