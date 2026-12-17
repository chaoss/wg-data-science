#!/usr/bin/env python3
import subprocess

data = subprocess.check_output(
    ["git", "log", "main", "--format=%H%x09%s", "--numstat", "-z"]
)

parts = data.decode("utf-8", errors="replace").split("\0")
current = None
added = removed = 0
rows = []

for part in parts:
    if not part:
        continue

    if "\t" in part and len(part.split("\t", 1)[0]) == 40:
        if current is not None:
            rows.append((current[0][:7], added, removed, current[1]))
        commit, subject = part.split("\t", 1)
        current = (commit, subject)
        added = removed = 0
        continue

    fields = part.split("\t", 2)
    if len(fields) >= 2:
        try:
            added += int(fields[0])
            removed += int(fields[1])
        except ValueError:
            pass

if current is not None:
    rows.append((current[0][:7], added, removed, current[1]))

# Find the max change for scaling the bars
max_lines = max((a + r for _, a, r, _ in rows), default=1)
max_bar_width = 40

for commit, plus, minus, subject in rows:
    total = plus + minus
    bar_len = int((total / max_lines) * max_bar_width) if max_lines > 0 else 0
    bar = "+" * int((plus / max(total, 1)) * bar_len) + "-" * (
        bar_len - int((plus / max(total, 1)) * bar_len)
    )
    print(f"{commit} |{bar:<{max_bar_width}}| +{plus} -{minus} {subject}")