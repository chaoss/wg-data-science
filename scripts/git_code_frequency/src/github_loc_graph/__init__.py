#!/usr/bin/env python3
import subprocess

import matplotlib.pyplot as plt


def get_commit_stats():
    # NUL separators keep filenames with spaces from breaking numstat parsing.
    data = subprocess.check_output(
        [
            "git",
            "log",
            "main",
            "--reverse",
            "--format=%H%x09%s",
            "--numstat",
            "-z",
        ]
    )

    parts = data.decode("utf-8", errors="replace").split("\0")
    commits = []
    current = None
    added = removed = 0

    for part in parts:
        if not part:
            continue

        # Commit header: full hash, then subject.
        if "\t" in part:
            commit, subject = part.split("\t", 1)
            if len(commit) == 40 and all(c in "0123456789abcdef" for c in commit):
                if current is not None:
                    commits.append((current, added, removed))
                current = f"{commit[:7]} {subject}"
                added = removed = 0
                continue

        # Numstat record: additions, deletions, and filename.
        fields = part.split("\t", 2)
        if len(fields) == 3:
            try:
                added += int(fields[0])
                removed += int(fields[1])
            except ValueError:
                # Binary files use "-" instead of line counts.
                pass

    if current is not None:
        commits.append((current, added, removed))

    return commits


commits = get_commit_stats()
if not commits:
    raise SystemExit("No commits found on main.")

labels = [commit for commit, _, _ in commits]
added = [count for _, count, _ in commits]
removed = [-count for _, _, count in commits]

fig_width = max(12, min(30, len(commits) * 0.03))
fig, ax = plt.subplots(figsize=(fig_width, 7))

x = range(len(commits))
ax.bar(x, added, label="Added")
ax.bar(x, removed, label="Removed")

ax.axhline(0, color="black", linewidth=0.8)
ax.set_title("Lines Added and Removed per Commit on main")
ax.set_xlabel("Commit (oldest to newest)")
ax.set_ylabel("Lines changed")
ax.legend()
ax.grid(axis="y", alpha=0.25)

# Avoid overcrowding labels on long histories.
if len(commits) <= 50:
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=90, fontsize=7)
else:
    ax.set_xticks([])

fig.tight_layout()
fig.savefig("commit-churn.png", dpi=150)
print(f"Saved graph to commit-churn.png ({len(commits)} commits)")