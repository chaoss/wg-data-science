#!/usr/bin/env python3
import sys

import matplotlib.pyplot as plt
import pygit2


def get_commit_stats(repo, ref_name):
    ref = repo.lookup_reference_dwim(ref_name)
    commit = ref.peel(pygit2.Commit)

    # Walk newest to oldest, then reverse for plotting.
    walker = repo.walk(commit.id, pygit2.GIT_SORT_TIME)
    rows = []

    for current in walker:
        added = removed = 0

        if current.parent_ids:
            parent = repo[current.parent_ids[0]]
            diff = repo.diff(parent, current)

            for patch in diff:
                stats = patch.line_stats
                added += stats[1]
                removed += stats[2]

        rows.append((current.id, current.message.splitlines()[0], added, removed))

    rows.reverse()
    return rows


repo = pygit2.Repository(".")
ref_name = sys.argv[1] if len(sys.argv) > 1 else "refs/heads/main"

try:
    commits = get_commit_stats(repo, ref_name)
except (KeyError, ValueError) as exc:
    raise SystemExit(f"Could not read ref {ref_name!r}: {exc}")

if not commits:
    raise SystemExit(f"No commits found for {ref_name!r}.")

added = [row[2] for row in commits]
removed = [-row[3] for row in commits]

fig_width = max(12, min(30, len(commits) * 0.03))
fig, ax = plt.subplots(figsize=(fig_width, 7))
x = range(len(commits))

ax.bar(x, added, label="Added")
ax.bar(x, removed, label="Removed")
ax.axhline(0, color="black", linewidth=0.8)
ax.set_title(f"Lines Added and Removed per Commit on {ref_name}")
ax.set_xlabel("Commit (oldest to newest)")
ax.set_ylabel("Lines changed")
ax.legend()
ax.grid(axis="y", alpha=0.25)

if len(commits) <= 50:
    labels = [f"{str(oid)[:7]} {subject}" for oid, subject, _, _ in commits]
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=90, fontsize=7)
else:
    ax.set_xticks([])

fig.tight_layout()
fig.savefig("commit-churn.png", dpi=150)
print(f"Saved graph to commit-churn.png ({len(commits)} commits)")