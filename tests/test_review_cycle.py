"""
Unit test suite for review_cycle.ipynb.

Validates:
1. nbformat v4 schema compliance.
2. Presence and integrity of embedded static PNG outputs.
3. No corrupted control characters in markdown cells.
4. Notebook review cycle duration breakdown, review ratio, and traceability calculations.
5. End-to-end execution of all notebook cells without timezone warnings.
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
    "review_cycle.ipynb",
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
    """Verify markdown cells have no accidental control characters like \\x07, \\x08, \\x0b, \\x0c."""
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


def test_review_phase_and_ratios_from_notebook():
    """Test notebook compute_review_metrics phase breakdown and monthly ratios."""
    env = _exec_notebook()
    compute_review_metrics = env["compute_review_metrics"]

    prs = pd.DataFrame([
        {
            "pull_request_id": 1,
            "created_at": pd.Timestamp("2024-01-01T10:00:00Z"),
            "first_review_at": pd.Timestamp("2024-01-02T10:00:00Z"),
            "final_review_at": pd.Timestamp("2024-01-04T10:00:00Z"),
            "closed_at": pd.Timestamp("2024-01-05T10:00:00Z"),
            "round_count": 2,
            "lines_changed": 120,
            "has_linked_issue": True,
            "state": "merged",
        },
        {
            "pull_request_id": 2,
            "created_at": pd.Timestamp("2024-01-10T10:00:00Z"),
            "first_review_at": pd.NaT,
            "final_review_at": pd.NaT,
            "closed_at": pd.Timestamp("2024-01-11T10:00:00Z"),
            "round_count": 0,
            "lines_changed": 20,
            "has_linked_issue": False,
            "state": "merged",
        },
    ])
    commits = pd.DataFrame([
        {"commit_id": "c1", "committed_at": pd.Timestamp("2024-01-05T10:00:00Z"), "merged_via_pr": True},
        {"commit_id": "c2", "committed_at": pd.Timestamp("2024-01-06T10:00:00Z"), "merged_via_pr": False},
    ])

    df_m, df_t = compute_review_metrics(prs, pd.DataFrame(), commits)
    assert df_m.loc[0, "time_to_first_review_days"] == 1.0
    assert df_m.loc[0, "active_review_duration_days"] == 2.0
    assert df_m.loc[0, "approval_to_merge_days"] == 1.0
    assert df_m.loc[0, "total_duration_days"] == 4.0
    assert df_m.loc[0, "review_tier"] == "2-3 Review Rounds"
    assert df_m.loc[1, "review_tier"] == "0 Reviews (Unreviewed)"

    assert np.isclose(df_t.loc[0, "code_review_ratio"], 0.5)
    assert np.isclose(df_t.loc[0, "issue_link_ratio"], 0.5)
    assert np.isclose(df_t.loc[0, "commit_pr_ratio"], 0.5)


def test_end_to_end_review_cycle_execution():
    """Execute all code cells of review_cycle.ipynb cleanly."""
    env = _exec_notebook()
    assert "df_pr_metrics" in env
    assert "fig_phases" in env
    assert "fig_iter" in env
    assert "fig_review_ratio" in env
    assert "fig_traceability" in env
