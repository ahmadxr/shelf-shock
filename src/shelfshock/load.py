"""Load the saved files into PostgreSQL and refuse data that fails a check.

Everything happens in one transaction. If a check fails, the database keeps
the tables it had before.
"""

from __future__ import annotations

import csv
import os
from collections.abc import Iterable

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg import sql

from shelfshock import download, sources
from shelfshock.paths import REFERENCE, ROOT

SQL = ROOT / "sql"


class LoadRefused(Exception):
    """The data or the target database is not what the load expects."""


def connect() -> psycopg.Connection:
    """Connect with the PG* settings in .env."""
    load_dotenv(ROOT / ".env")
    name = os.environ.get("PGDATABASE", "")
    # The load drops whole schemas with common names such as "raw" and "marts".
    if not name.startswith("shelfshock"):
        raise LoadRefused(
            f"PGDATABASE is '{name}'. It must start with 'shelfshock', because the load "
            "deletes and rebuilds its tables. Copy .env.example to .env and fill it in."
        )
    return psycopg.connect(connect_timeout=10)


def _month(period: pd.Period) -> str:
    return f"{period}-01"


def _copy(conn: psycopg.Connection, table: str, rows: Iterable[tuple]) -> None:
    schema, name = table.split(".")
    with conn.cursor().copy(sql.SQL("copy {} from stdin").format(sql.Identifier(schema, name))) as c:
        for row in rows:
            c.write_row(tuple(None if pd.isna(v) else v for v in row))


def _reference(name: str) -> list[tuple]:
    with (REFERENCE / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))[1:]
    return [tuple(v or None for v in row) for row in rows]


def load_raw(conn: psycopg.Connection) -> None:
    for name in ("item_map", "cpi_groups", "corrections", "check_exceptions"):
        _copy(conn, f"reference.{name}", _reference(name))

    _copy(conn, "raw.source_file", (tuple(r.values()) for r in download.read_manifest().values()))

    tables = [f"cpi_{n}" for n in download.CPI_TABLES.values()]
    tables += [f"prices_{n}" for n in download.ITEM_TABLES.values()]
    for table in tables:
        data = sources.capmas(table)
        _copy(conn, "raw.capmas", ((r.table, r.series, _month(r.month), r.value) for r in data.itertuples()))

    for series in download.FAO_SERIES:
        _copy(conn, "raw.fao_price", ((series, _month(m), v) for m, v in sources.fao(series).items()))
    _copy(conn, "raw.gold_egypt", ((d.date(), v) for d, v in sources.gold_egypt_daily().items()))
    for source, rate in (
        ("IMF", sources.imf("official_rate_average")),
        ("World Bank", sources.worldbank_official_rate()),
    ):
        _copy(conn, "raw.official_rate", ((source, _month(m), v) for m, v in rate.items()))
    _copy(conn, "raw.world_price", ((n, _month(m), v) for n, m, v in sources.world_prices()))


def run_checks(conn: psycopg.Connection) -> tuple[int, list[tuple]]:
    """Return the number of checks and the problems that nobody has explained.

    A problem is a finding that check_exceptions.csv does not list, or an entry
    in that list that no longer matches any finding.
    """
    conn.execute("drop table if exists checks.finding")
    conn.execute("create table checks.finding (check_name text, series text, month date, detail text)")
    files = sorted((SQL / "checks").glob("*.sql"))
    for file in files:
        conn.execute(
            sql.SQL("insert into checks.finding select {}, f.* from ({}) f").format(
                sql.Literal(file.stem), sql.SQL(file.read_text(encoding="utf-8"))
            )
        )
    problems = conn.execute(
        """
        select f.check_name, f.series, to_char(f.month, 'YYYY-MM'), f.detail
        from checks.finding f
        left join reference.check_exceptions e
            on e.check_name = f.check_name and e.series = f.series
            and to_date(e.month, 'YYYY-MM') = f.month
        where e.series is null
        union all
        select e.check_name, e.series, e.month, 'listed as an exception, but no longer found'
        from reference.check_exceptions e
        left join checks.finding f
            on e.check_name = f.check_name and e.series = f.series
            and to_date(e.month, 'YYYY-MM') = f.month
        where f.series is null
        order by 1, 2, 3
        """
    ).fetchall()
    return len(files), problems


def build(conn: psycopg.Connection) -> None:
    """Rebuild every layer on an open connection. The caller commits."""
    for step in ("01_raw", "02_staging", "03_marts"):
        conn.execute((SQL / f"{step}.sql").read_text(encoding="utf-8"))
        if step == "01_raw":
            load_raw(conn)


def summary(conn: psycopg.Connection) -> list[tuple[str, int, str]]:
    """Rows and a fingerprint for each mart. Equal fingerprints mean equal data."""
    names = conn.execute(
        "select table_name from information_schema.tables where table_schema = 'marts' order by 1"
    ).fetchall()
    out = []
    for (name,) in names:
        count, mark = conn.execute(
            sql.SQL(
                "select count(*), md5(string_agg(t::text, '|' order by t::text collate \"C\")) from {} t"
            ).format(sql.Identifier("marts", name))
        ).fetchone()
        out.append((name, count, mark[:12]))
    return out
