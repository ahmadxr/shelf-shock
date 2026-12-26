"""Rebuild the database from the saved files.

Run:  uv run python -m shelfshock.run         (load the files in data/raw/)
      uv run python -m shelfshock.run --all   (first download files that are missing or damaged)
"""

from __future__ import annotations

import argparse
import sys

import psycopg

from shelfshock import download, load


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="download missing or damaged files first")
    if parser.parse_args().all:
        download.pull()

    changed = download.verify()
    if changed or not download.read_manifest():
        print(f"Stopped. Files missing or different from data/manifest.csv: {changed[:5] or 'all'}")
        return 1

    try:
        with load.connect() as conn:  # commits at the end, or undoes everything on an error
            load.build(conn)
            checks, problems = load.run_checks(conn)
            if problems:
                for check, series, month, detail in problems:
                    print(f"  {check}: {series} {month}: {detail}")
                raise load.LoadRefused(f"{len(problems)} problems. The database was not changed.")
            tables = load.summary(conn)
    except load.LoadRefused as why:
        print(f"Stopped. {why}")
        return 1
    except psycopg.OperationalError as why:
        print(f"Stopped. PostgreSQL: {why}")
        return 1

    print(f"All {checks} checks pass.")
    for name, rows, mark in tables:
        print(f"  {name:<26}{rows:>6} rows  {mark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
