"""
Unit test suite for contributor_lifecycle.ipynb.

Validates:
1. nbformat v4 schema compliance.
2. Presence and integrity of embedded static PNG outputs.
3. Canonical explorer_contributor_actions categorization and tenure cohorts from the notebook.
4. Kaplan-Meier survival curve mathematical correctness via notebook implementation.
5. Quarterly transition lifecycle states (Active <=30d, Drifting 31-90d, Away >90d).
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
    "contributor_lifecycle.ipynb",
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


def test_canonical_actions_and_tenure_cohorts():
    """Verify canonical CollectOSS explorer_contributor_actions mapping and tenure bins."""
    env = _exec_notebook()
    compute_contributor_metrics = env["compute_contributor_metrics"]

    now = pd.Timestamp("2024-06-01T00:00:00Z")
    sample = pd.DataFrame([
        {"cntrb_id": "c1", "login": "u1", "action": "pull_request_open", "created_at": now - pd.Timedelta(days=400)},
        {"cntrb_id": "c1", "login": "u1", "action": "pull_request_review_APPROVED", "created_at": now - pd.Timedelta(days=5)},
        {"cntrb_id": "c2", "login": "u2", "action": "issue_opened", "created_at": now - pd.Timedelta(days=100)},
        {"cntrb_id": "c2", "login": "u2", "action": "issue_comment", "created_at": now - pd.Timedelta(days=80)},
        {"cntrb_id": "c3", "login": "u3", "action": "pull_request_comment", "created_at": now - pd.Timedelta(days=200)},
    ])

    summary, _ = compute_contributor_metrics(sample, inactivity_threshold_days=90)
    by_id = summary.set_index("cntrb_id")

    assert by_id.loc["c1", "entry_channel"] == "Pull Request"
    assert by_id.loc["c1", "tenure_cohort"] == "Core (1y+)"
    assert by_id.loc["c1", "churned"] == 0

    assert by_id.loc["c2", "entry_channel"] == "Issue"
    assert by_id.loc["c2", "tenure_cohort"] == "Short-term (1-30d)"
    assert by_id.loc["c2", "churned"] == 0

    # Comment-only onboarding must map to Discussion/Other, not Pull Request
    assert by_id.loc["c3", "entry_channel"] == "Discussion/Other"
    assert by_id.loc["c3", "tenure_cohort"] == "One-time (< 1d)"
    assert by_id.loc["c3", "churned"] == 1


def test_kaplan_meier_survival_function():
    """Test notebook Kaplan-Meier estimator monotonicity and censoring bounds."""
    env = _exec_notebook()
    compute_km = env["compute_kaplan_meier"]

    durations = np.array([5, 10, 15, 20, 25, 30])
    events = np.array([1, 1, 0, 1, 0, 1])
    km_df = compute_km(durations, events)

    probs = km_df["survival_probability"].values
    assert probs[0] == 1.0
    assert (probs >= 0.0).all() and (probs <= 1.0).all()
    assert np.all(np.diff(probs) <= 0)


def test_lifecycle_transition_states():
    """Verify Active (<=30d), Drifting (31-90d), and Away (>90d) state counts."""
    env = _exec_notebook()
    compute_states = env["compute_lifecycle_states_over_time"]

    start = pd.Timestamp("2024-01-01T00:00:00Z")
    df_test = pd.DataFrame([
        {"cntrb_id": "away_user", "created_at": start},
        {"cntrb_id": "drifting_user", "created_at": start + pd.Timedelta(days=100)},
        {"cntrb_id": "active_user", "created_at": start + pd.Timedelta(days=145)},
        {"cntrb_id": "anchor_end", "created_at": start + pd.Timedelta(days=160)},
    ])
    states = compute_states(df_test, active_days=30, drifting_days=90)
    assert not states.empty
    last_row = states.iloc[-1]
    assert last_row["Active"] >= 1
    assert last_row["Drifting (At-Risk)"] >= 1
    assert last_row["Away (Lapsed)"] >= 1


def test_end_to_end_lifecycle_execution():
    """Execute all code cells of the notebook cleanly."""
    env = _exec_notebook()
    assert "cntrb_df" in env
    assert "fig1" in env
    assert "fig2" in env
    assert "fig3" in env
    assert "fig4" in env
