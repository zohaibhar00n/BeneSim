"""Facts about BeneSim shown on Home, Help and in reports."""

APP_NAME = "BeneSim"
APP_TAGLINE = "Mineral Processing Simulation Suite"
APP_HEADLINE = "Simulate a concentrator, unit by unit and as a whole plant"  # Home hero title
APP_VERSION = "1.3"  # P27-P31: spirals, tables, mineral tracking, Attock template, compare with MODSIM (git tag v1.3)
AUTHOR = "Zohaib"
REG_NO = "2023-MIN-06"
DEPARTMENT = "Department of Mining Engineering, UET Lahore"
COURSE = "Mineral Processing"
SUPERVISOR = "[Supervisor name]"
# How BeneSim was made (Prompt 26, docs/AI_USE.md); the name and registration number are those of the report cover.
CREDIT = (f"Developed by {AUTHOR}, {REG_NO} with the help of an AI coding assistant; models from King (2012); "
          "results checked against the book or by tests.")
REFERENCE = (
    "King, R.P. (2012). Modeling and Simulation of Mineral Processing Systems, "
    "2nd ed. Society for Mining, Metallurgy, and Exploration (SME), Englewood, Colorado."
)

# Later prompts append the papers they name, as full citations.
REFERENCES: list[str] = [REFERENCE]
