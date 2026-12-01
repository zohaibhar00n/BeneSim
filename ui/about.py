"""Facts about BeneSim shown on Home, Help and in reports."""

APP_NAME = "BeneSim"
APP_TAGLINE = "Mineral Processing Simulation Suite"
APP_HEADLINE = "Simulate a concentrator, unit by unit and as a whole plant"  # Home hero title
APP_VERSION = "1.1"  # P25: BeneSim 2.0 interface (git tag v1.1)
AUTHOR = "Zohaib"
REG_NO = "2023-MIN-06"
DEPARTMENT = "Department of Mining Engineering, UET Lahore"
COURSE = "Mineral Processing"
SUPERVISOR = "[Supervisor name]"
REFERENCE = (
    "King, R.P. (2012). Modeling and Simulation of Mineral Processing Systems, "
    "2nd ed. Society for Mining, Metallurgy, and Exploration (SME), Englewood, Colorado."
)

# Later prompts append the papers they name, as full citations.
REFERENCES: list[str] = [REFERENCE]
