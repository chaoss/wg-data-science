import os
import ast
import base64
import json
import struct
import pytest
import nbformat
import pandas as pd
import numpy as np

NOTEBOOK_PATH = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "collectoss-analysis", "8knot", "company_pr_activity.ipynb"
))


def _load_notebook_helpers():
    """Execute notebook setup and normalization cell to test the actual notebook functions."""
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)

    ns = {}
    # Execute imports (cell 2) and normalization helpers (cell 16 up to function definitions)
    exec(compile(ast.parse(nb.cells[2].source), "<cell_2>", "exec"), ns)
    tree16 = ast.parse(nb.cells[16].source)
    helper_nodes = [
        node for node in tree16.body
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef))
        or (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in {"GENERIC_DOMAINS", "UNAFFILIATED_PATTERNS"}
        )
    ]
    mod = ast.Module(body=helper_nodes, type_ignores=[])
    exec(compile(mod, "<cell_16_helpers>", "exec"), ns)
    return ns


# ---------------------------------------------------------------------------
# Test 1: Notebook Schema, Structure, and Embedded PNG Outputs
# ---------------------------------------------------------------------------
def test_notebook_schema_and_validity():
    """Verify that the notebook is valid JSON and complies with the nbformat 4 schema."""
    assert os.path.isfile(NOTEBOOK_PATH), f"Notebook file not found at: {NOTEBOOK_PATH}"
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)
    nbformat.validate(nb)
    assert len(nb.cells) >= 20, f"Expected at least 20 cells, got {len(nb.cells)}"


def test_notebook_has_rendered_png_outputs():
    """Verify that all visualization cells contain valid embedded PNG outputs for GitHub and ReviewNB."""
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = json.load(f)

    png_count = 0
    for cell in nb.get("cells", []):
        for output in cell.get("outputs", []):
            data = output.get("data", {})
            if "image/png" in data:
                png_raw = data["image/png"]
                if isinstance(png_raw, list):
                    png_raw = "".join(png_raw)
                png_bytes = base64.b64decode(png_raw.strip())
                assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n", "Invalid PNG header"
                w, h = struct.unpack(">II", png_bytes[16:24])
                assert w > 0 and h > 0, "Invalid image dimensions"
                png_count += 1

    assert png_count >= 6, f"Expected at least 6 PNG outputs, found {png_count}"


# ---------------------------------------------------------------------------
# Test 2: Dynamic Normalization Logic (Tested Directly from Notebook)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("raw_company,email_list,expected", [
    ("Alpha Corp, Inc.", "dev@alpha-corp.example", "Alpha Corp"),
    ("@alpha-corp", None, "Alpha-Corp"),
    ("Beta Technologies LLC", None, "Beta Technologies"),
    ("none", None, "Independent / Unaffiliated"),
    ("Self", "freelance@gmail.com", "Independent / Unaffiliated"),
    ("student", None, "Independent / Unaffiliated"),
    (None, "dev@example-org.com", "Example Org"),
    (None, "user@gmail.com", "Independent / Unaffiliated"),
    (None, "contributor@users.noreply.github.com", "Independent / Unaffiliated"),
    ("Acme Software Corp.", "eng@acme.example", "Acme Software"),
])
def test_company_initial_normalization(raw_company, email_list, expected):
    ns = _load_notebook_helpers()
    assert ns["get_initial_org"](raw_company, email_list) == expected


def test_dynamic_fuzzy_grouping():
    ns = _load_notebook_helpers()
    series = pd.Series([
        "Alpha Corp", "Alpha Corp", "Alpha-Corp", "Alpha",
        "Beta Systems", "Beta Systems", "Beta",
        "Independent / Unaffiliated", "Independent / Unaffiliated",
    ])
    fmap = ns["fuzzy_group_organizations"](series, score_cutoff=70)
    grouped = series.map(lambda x: fmap.get(x, x))

    assert grouped.iloc[2] == "Alpha Corp"
    assert grouped.iloc[3] == "Alpha Corp"
    assert grouped.iloc[6] == "Beta Systems"
    assert grouped.iloc[7] == "Independent / Unaffiliated"


# ---------------------------------------------------------------------------
# Test 3: Aggregation, Market Share, and Corporate HHI Integrity
# ---------------------------------------------------------------------------
def test_market_share_and_hhi_calculations():
    data = pd.DataFrame([
        {"org": "Company A", "is_merged": True},
        {"org": "Company A", "is_merged": True},
        {"org": "Company A", "is_merged": False},
        {"org": "Company B", "is_merged": True},
        {"org": "Company B", "is_merged": False},
        {"org": "Independent / Unaffiliated", "is_merged": True},
    ])
    total_sub = len(data)
    total_mrg = data["is_merged"].sum()

    summary = data.groupby("org").agg(
        prs_submitted=("is_merged", "count"),
        prs_merged=("is_merged", "sum"),
    ).reset_index()

    summary["share_of_sub"] = (summary["prs_submitted"] / total_sub) * 100
    summary["share_of_mrg"] = (summary["prs_merged"] / total_mrg) * 100
    summary["merge_rate"] = (summary["prs_merged"] / summary["prs_submitted"]) * 100

    assert round(summary["share_of_sub"].sum(), 2) == 100.0
    assert round(summary["share_of_mrg"].sum(), 2) == 100.0
    assert round(summary.loc[summary["org"] == "Company A", "merge_rate"].values[0], 1) == 66.7

    corp = summary[summary["org"] != "Independent / Unaffiliated"]
    corp_shares = (corp["prs_merged"] / corp["prs_merged"].sum()) * 100.0
    hhi = np.sum(corp_shares ** 2)
    # 2/3 (66.67%) and 1/3 (33.33%) -> 5555.6
    assert round(hhi, 1) == 5555.6


# ---------------------------------------------------------------------------
# Test 4: End-to-End Notebook Code Execution
# ---------------------------------------------------------------------------
def test_end_to_end_notebook_execution():
    """Verify that every single code cell in the notebook executes successfully."""
    import plotly.graph_objects as go
    orig_show = go.Figure.show
    go.Figure.show = lambda self, *args, **kwargs: None

    try:
        with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
            nb = nbformat.read(f, as_version=4)

        namespace = {}
        for i, cell in enumerate(nb.cells):
            if cell.cell_type != "code":
                continue
            tree = ast.parse(cell.source)
            code = compile(tree, f"<cell_{i}>", "exec")
            exec(code, namespace)

        assert "summary_with_other" in namespace
        assert "hhi_val" in namespace
        assert "fig_market_share" in namespace
        assert "fig_hhi" in namespace
    finally:
        go.Figure.show = orig_show
