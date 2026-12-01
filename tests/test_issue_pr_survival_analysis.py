"""
Unit test suite for issue_pr_survival_analysis.ipynb.

Validates:
1. nbformat v4 schema compliance.
2. No accidental control characters in markdown cells.
3. Presence and integrity of embedded static PNG outputs.
4. Notebook Kaplan-Meier survival curve and cohort preparation logic.
5. Survival quantile computation logic.
6. End-to-end execution of all notebook cells.
"""
import ast
import base64
from functools import lru_cache
import json
import os
import struct
import nbformat
import numpy as np
import pandas as pd

NOTEBOOK_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "collectoss-analysis",
    "8knot",
    "issue_pr_survival_analysis.ipynb",
)


@lru_cache(maxsize=1)
def _exec_notebook():
    import plotly.graph_objects as go
    orig_show = go.Figure.show
    go.Figure.show = lambda *args, **kwargs: None
    env = {}
    try:
        with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
            nb = nbformat.read(f, as_version=4)
        for idx, cell in enumerate(nb.cells):
            if cell.cell_type == "code":
                exec(compile(ast.parse(cell.source), f"<cell_{idx}>", "exec"), env)
        return env
    finally:
        go.Figure.show = orig_show


def test_notebook_schema_and_validity():
    """Verify notebook is valid JSON and strictly complies with nbformat 4 schema."""
    assert os.path.isfile(NOTEBOOK_PATH), f"Notebook not found: {NOTEBOOK_PATH}"
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)
    nbformat.validate(nb)


def test_markdown_has_no_control_escapes():
    """Verify markdown cells contain no accidental LaTeX/escape control characters."""
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)
    for idx, cell in enumerate(nb.cells):
        if cell.cell_type == "markdown":
            for bad in ("\x07", "\x08", "\x0b", "\x0c", "\r"):
                assert bad not in cell.source, f"Control escape {bad!r} found in markdown cell {idx}"


def test_notebook_has_rendered_png_outputs():
    """Ensure all visualization cells contain valid pre-rendered PNG data."""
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

    assert png_count >= 4, f"Expected at least 4 PNG outputs, found {png_count}"


def test_km_curve_and_cohorts_from_notebook():
    """Verify notebook prepare_survival_cohorts and compute_km_curve behavior."""
    env = _exec_notebook()
    compute_km_curve = env["compute_km_curve"]
    prepare_survival_cohorts = env["prepare_survival_cohorts"]
    compute_quantiles_table = env["compute_quantiles_table"]

    now = pd.Timestamp("2024-06-01T00:00:00Z")
    issues = pd.DataFrame([
        {
            "issue_id": 1,
            "created_at": now - pd.Timedelta(days=10),
            "first_response_at": now - pd.Timedelta(days=8),
            "closed_at": now - pd.Timedelta(days=4),
        },
        {
            "issue_id": 2,
            "created_at": now - pd.Timedelta(days=5),
            "first_response_at": pd.NaT,
            "closed_at": pd.NaT,
        },
    ])
    prs = pd.DataFrame([
        {
            "pull_request_id": 10,
            "created_at": now - pd.Timedelta(days=12),
            "first_review_at": now - pd.Timedelta(days=11),
            "closed_at": now - pd.Timedelta(days=7),
            "merged_at": now - pd.Timedelta(days=7),
        },
        {
            "pull_request_id": 11,
            "created_at": now - pd.Timedelta(days=20),
            "first_review_at": now - pd.Timedelta(days=17),
            "closed_at": now - pd.Timedelta(days=5),
            "merged_at": pd.NaT,
        },
    ])

    cohorts = prepare_survival_cohorts(issues, prs, now=now)
    assert cohorts["issue_response"][1].tolist() == [1, 0]
    assert cohorts["pr_merged"][1].tolist() == [1]
    assert cohorts["pr_unmerged"][1].tolist() == [1]

    km = compute_km_curve(np.array([2.0, 5.0, 7.0, 10.0]), np.array([1, 1, 0, 1]), max_days=30.0)
    assert km["survival"][0] == 1.0
    assert np.all(np.diff(km["survival"]) <= 0)

    q_df = compute_quantiles_table(env["cohorts"])
    assert len(q_df) == 4
    assert "50% Median (Days)" in q_df.columns


def test_end_to_end_survival_execution():
    """Execute all code cells of issue_pr_survival_analysis.ipynb cleanly."""
    env = _exec_notebook()
    assert "cohorts" in env
    assert "fig_whiteboard" in env
    assert "fig_pr_compare" in env
    assert "fig_table" in env
    assert "fig_inventory" in env
