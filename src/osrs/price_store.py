"""
Read access to OSRS item price history.

Two storage backends exist while the migration settles:
- "market": TimescaleDB hypertables market.latest / market.p5min / market.p1h
            (one table per granularity, keyed on (item_id, "timestamp")).
- "legacy": one table per item and granularity, prices."<item_id>_<type>".

Rows come back as dicts with the same keys either way. "timestamp" is a naive
datetime in US/Eastern local time, which is what the legacy tables always held.

To read from the legacy tables again, set OSRS_PRICE_BACKEND=legacy in the
environment of the process (or change PRICE_BACKEND below).
"""

import os

from psycopg2 import sql

PRICE_BACKEND = os.environ.get("OSRS_PRICE_BACKEND", "market")
LOCAL_TZ = "US/Eastern"

TABLE_TYPES = ("latest", "5min", "1h")

_MARKET_TABLES = {"latest": "latest", "5min": "p5min", "1h": "p1h"}

_COLUMNS = {
    "latest": ("high", "highTime", "low", "lowTime"),
    "5min": ("avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume"),
    "1h": ("avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume"),
}


def _query(table_type: str, item_id: int, with_range: bool, descending: bool, with_limit: bool):
    if table_type not in TABLE_TYPES:
        raise ValueError(f"table_type must be one of {TABLE_TYPES}, got '{table_type}'")
    item_id = int(item_id)
    cols = sql.SQL(", ").join(sql.SQL("t.") + sql.Identifier(c) for c in _COLUMNS[table_type])
    tz = sql.Literal(LOCAL_TZ)

    if PRICE_BACKEND == "legacy":
        ts_out = sql.SQL('t."timestamp"')
        source = sql.SQL("prices.{} AS t").format(sql.Identifier(f"{item_id}_{table_type}"))
        where = sql.SQL("TRUE")
        start, end = sql.SQL("%(start)s::timestamp"), sql.SQL("%(end)s::timestamp")
    else:
        # Stored as timestamptz; hand back naive local time like the legacy tables.
        # WHERE/ORDER BY use the raw column so TimescaleDB can scan chunks in order.
        ts_out = sql.SQL('(t."timestamp" AT TIME ZONE {})').format(tz)
        source = sql.SQL("market.{} AS t").format(sql.Identifier(_MARKET_TABLES[table_type]))
        where = sql.SQL("t.item_id = %(item_id)s")
        start = sql.SQL("(%(start)s::timestamp AT TIME ZONE {})").format(tz)
        end = sql.SQL("(%(end)s::timestamp AT TIME ZONE {})").format(tz)

    if with_range:
        where = sql.SQL('{} AND t."timestamp" > {} AND t."timestamp" < {}').format(where, start, end)

    query = sql.SQL('SELECT {ts} AS "timestamp", {cols} FROM {src} WHERE {where} '
                    'ORDER BY t."timestamp" {order}{limit}').format(
        ts=ts_out,
        cols=cols,
        src=source,
        where=where,
        order=sql.SQL("DESC" if descending else "ASC"),
        limit=sql.SQL(" LIMIT %(limit)s") if with_limit else sql.SQL(""),
    )
    return query, item_id


def fetch_latest_prices(cursor, item_id: int, table_type: str, limit: int = 3) -> list[dict]:
    """Newest `limit` rows for one item, newest first."""
    query, item_id = _query(table_type, item_id, with_range=False, descending=True, with_limit=True)
    cursor.execute(query, {"item_id": item_id, "limit": int(limit)})
    return [dict(r) for r in cursor.fetchall()]


def fetch_prices_between(cursor, item_id: int, table_type: str, start, end,
                         descending: bool = True) -> list[dict]:
    """
    Rows for one item with start < timestamp < end. `start`/`end` are naive
    datetimes in US/Eastern local time (as produced by
    item_properties.prepare_datetime_for_timestamp_column).
    """
    query, item_id = _query(table_type, item_id, with_range=True, descending=descending, with_limit=False)
    cursor.execute(query, {"item_id": item_id, "start": start, "end": end})
    return [dict(r) for r in cursor.fetchall()]
