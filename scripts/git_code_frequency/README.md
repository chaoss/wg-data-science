# Git Code Frequency Script

This script was created to analyze the Code Frequency of the CollectOSS project.

It is essentially an attempt to copy the [Github Graph](https://github.com/chaoss/wg-data-science/graphs/code-frequency) of the same name because the CollectOSS repo has more commits than the github graph will show.

## How it works

The script reads from a locally cloned git repo and analyzes its commits on the provided branch (default: main).


Given the unique quirks of the CollectOSS repo, this analysis also:
- caps diff visualization lines (added and removed bars) at 50,000 LOC so the smaller changes arent dwarfed
- commits with under 50 combined LOC changes (# added + removed lines) are skipped to filter the graph to more interesting commits (for CollectOSS, this takes a ~10k commit repo and reduces it to the 4k most interesting commits by diff size)
- 

## Installation

This folder uses `uv` as a python dependency manager. Dependency install and virtual env management is essentially automatic.

## Usage

This script is built as a CLI tool. It can be run with `uv run github-loc-graph`. Running with `--help` will produce a help menu.

The only required argument is positional and is the path to the on-disk clone of the repo you want to analyze.