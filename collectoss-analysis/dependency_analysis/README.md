# Dependency analysis

A first look at the dependency tables in the CollectOSS sample database.

## What is in this folder

`dependency_analysis.ipynb` reads four tables from the `data` schema and shows what they hold.

1. `repo_deps_libyear` for dependency freshness (how many years behind the latest release).
2. `repo_dependencies` for the modules each repo imports in its code.
3. `repo_deps_scorecard` for OpenSSF Scorecard checks, with a closer look at the three that relate to dependencies.
4. `repo` to show repo names instead of ids.

## What it found in the sample data

1. Libyear data covers one repo only (grimoirelab-perceval-opnfv). 16 of its 24 packages are up to date, and one package (requests, 2.7.0 against 2.33.1) makes up about 81% of the total libyear.
2. The imports table lists standard library and the repo's own modules as well as third party packages, and its names do not match the package names in the libyear table.
3. Scorecard covers six repos. Five of the six show no dependency update tool in the newest scan.
4. The augur repo was scanned twice on the same commit and the Dependency-Update-Tool check changed from 10 to 0 between scans, so single Scorecard results should be treated as snapshots.

These are limits of a small sample database, so please read the numbers as a first look and not as a statement about any project.

## How to run it

1. Start the sample database by following the CollectOSS docs page for the sample database (it listens on port 5433).
2. Install the packages with `pip install pandas matplotlib sqlalchemy psycopg2-binary jupyter`.
3. Open `dependency_analysis.ipynb` in Jupyter and run all cells from the top.

The notebook uses the public sample credentials from the docs. To read exported csv files instead, set the environment variable `DEP_CSV_FOLDER` to the folder that holds them (`libyear.csv`, `dependencies.csv`, `scorecard.csv`, `repo.csv`).
