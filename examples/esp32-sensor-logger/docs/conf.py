"""
Sphinx configuration for the ESP32 Sensor Logger project documentation.
Uses sphinx-needs to render requirements, architecture, design, and test cases.
"""

project = "ESP32 Sensor Logger"
author = "ESD AI"
release = "0.1.0"

extensions = [
    "sphinx_needs",
    "sphinx.ext.autodoc",
]

# sphinx-needs: need types must match RST directives in needs/ directory
needs_types = [
    {
        "directive": "stakeholder_use_case",
        "title": "Stakeholder Use Case",
        "prefix": "SHUC_",
        "color": "#BBDAFF",
        "style": "card",
    },
    {
        "directive": "sw_requirement",
        "title": "Software Requirement",
        "prefix": "SWRQ_",
        "color": "#DCE3F5",
        "style": "card",
    },
    {
        "directive": "sw_architecture",
        "title": "Software Architecture",
        "prefix": "SWA_",
        "color": "#D5E8D4",
        "style": "card",
    },
    {
        "directive": "sw_design",
        "title": "Software Design",
        "prefix": "DD_",
        "color": "#FFF2CC",
        "style": "card",
    },
    {
        "directive": "test_case",
        "title": "Test Case",
        "prefix": "TC_",
        "color": "#F8CECC",
        "style": "card",
    },
]

# sphinx-needs: link types between need types
needs_extra_links = [
    {"option": "derives_from", "incoming": "derived by", "outgoing": "derives from"},
    {"option": "satisfies",    "incoming": "satisfied by", "outgoing": "satisfies"},
    {"option": "refines",      "incoming": "refined by",  "outgoing": "refines"},
    {"option": "verified_by",  "incoming": "verifies",    "outgoing": "verified by"},
]

# needs.json export path (used by esd_mcp_trace gap_report)
needs_build_json = True
needs_json_path = "../needs/needs.json"

html_theme = "alabaster"
exclude_patterns = ["_build"]
