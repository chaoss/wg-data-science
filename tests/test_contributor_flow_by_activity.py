"""
Unit test suite for contributor_flow_by_activity.ipynb.

Validates:
1. nbformat v4 schema compliance.
2. Presence and integrity of embedded static PNG outputs.
3. Canonical explorer_contributor_actions categorization and cohort ordering.
4. Retention matrix calculation and percentage bounds from notebook implementation.
5. End-to-end execution of all notebook cells.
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
    "contributor_flow_by_activity.ipynb",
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


def test_canonical_activity_classification_and_cohort_order():
    """Verify CollectOSS explorer_contributor_actions mapping and chronological first-action cohorting."""
    env = _exec_notebook()
    categorize_activity = env["categorize_activity"]

    assert categorize_activity("pull_request_open") == "Code & PRs"
    assert categorize_activity("pull_request_merged") == "Code & PRs"
    assert categorize_activity("commit") == "Code & PRs"
    assert categorize_activity("pull_request_review_APPROVED") == "Code Reviews"
    assert categorize_activity("pull_request_review_CHANGES_REQUESTED") == "Code Reviews"
    assert categorize_activity("pull_request_comment") == "Code Reviews"
    assert categorize_activity("issue_opened") == "Issues & Triage"
    assert categorize_activity("issue_closed") == "Issues & Triage"
    assert categorize_activity("issue_comment") == "Issues & Triage"

    # First-action cohorting must use earliest timestamp regardless of input row order
    first_acts = env["first_acts"]
    df_actions = env["df_actions"]
    earliest_by_user = df_actions.groupby("cntrb_id")["created_at"].min()
    merged = first_acts.set_index("cntrb_id")["first_activity"]
    assert (merged == earliest_by_user).all()


def test_retention_matrix_bounds():
    """Verify notebook retention matrices stay bounded in [0, 100] with 100% at elapsed Q0."""
    env = _exec_notebook()
    z_all = env["z_all"]
    valid = z_all[~np.isnan(z_all)]
    assert (valid >= 0.0).all() and (valid <= 100.0).all()
    assert np.allclose(z_all[:, 0], 100.0)


def test_end_to_end_contributor_flow_execution():
    """Execute all code cells of contributor_flow_by_activity.ipynb cleanly."""
    env = _exec_notebook()
    assert "fig_heatmap" in env
    assert "fig_sankey" in env
    assert "fig_mix" in env
    assert "fig_decay" in env
