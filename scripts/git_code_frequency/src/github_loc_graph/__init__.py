#!/usr/bin/env python3
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pygit2
import numpy as np

def get_commit_stats(repo, ref_name, limit=3000):
    ref = repo.lookup_reference_dwim(ref_name)
    tip = ref.peel(pygit2.Commit)

    counted = 0

    # Walk newest to oldest, then reverse for plotting.
    walker = repo.walk(tip.id, pygit2.GIT_SORT_TIME)
    rows = []

    for commit in walker:
        added = removed = net = 0
        if counted >= limit:
            continue

        # For merge commits, compare against the first parent.
        if commit.parent_ids:
            parent = repo[commit.parent_ids[0]]
            diff = repo.diff(parent, commit)

            for patch in diff:
                _, additions, deletions = patch.line_stats
                added += additions
                removed += deletions
        upper_cap = 50_000
        if added > upper_cap:
            added = upper_cap
        if removed > upper_cap:
            removed = upper_cap

        lower_cap = 50
        if added < lower_cap and removed < lower_cap:
            continue

        net = added - removed

        subject = commit.message.splitlines()[0] if commit.message else ""
        rows.append((str(commit.id), subject, added, removed, net))
        counted += 1

    rows.reverse()
    return rows

def rolling_avg(y, window=5):
    average_y = y[0:window-1]

    for ind in range(len(y) - window + 1):
        average_y.append(np.mean(y[ind:ind+window]))
    return average_y

def main():
    parser = argparse.ArgumentParser(
        description="Plot added and removed lines per commit."
    )
    parser.add_argument("repo", type=Path, help="Path to the Git repository")
    parser.add_argument(
        "ref",
        nargs="?",
        default="refs/heads/main",
        help="Branch or ref to plot (default: refs/heads/main)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("commit-churn.png"),
        help="Output image path (default: commit-churn.png)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=3000,
        help="limit number of recent commits to process",
    )
    args = parser.parse_args()

    try:
        repo = pygit2.Repository(str(args.repo))
        commits = get_commit_stats(repo, args.ref, limit=args.limit)
    except (KeyError, ValueError, pygit2.GitError) as exc:
        parser.error(f"could not read repo/ref: {exc}")

    if not commits:
        parser.error(f"no commits found for ref {args.ref!r}")

    added = [row[2] for row in commits]
    removed = [-row[3] for row in commits]
    net = [row[4] for row in commits]
    window = 20
    netavg = rolling_avg(net, window = 20)




    fig_width = max(12, min(30, len(commits) * 0.03))
    fig, ax = plt.subplots(figsize=(fig_width, 7))
    x = range(len(commits))

    ax.bar(x, added, label="Added")
    ax.bar(x, removed, label="Removed")
    ax.plot(x, netavg, label=f"Net (rolling average {window} samples)")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title(f"Lines Added and Removed per Commit on {args.ref}")
    ax.set_xlabel("Commit (oldest to newest)")
    ax.set_ylabel("Lines changed")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)

    if len(commits) <= 50:
        labels = [f"{oid[:7]} {subject}" for oid, subject, _, _ in commits]
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels, rotation=90, fontsize=7)
    else:
        ax.set_xticks([])

    fig.tight_layout()
    fig.savefig(args.output, dpi=150)
    print(f"Saved graph to {args.output} ({len(commits)} commits)")


if __name__ == "__main__":
    main()