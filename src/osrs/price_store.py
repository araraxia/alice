"""
Read access to OSRS item price history in the TimescaleDB hypertables
market.latest / market.p5min / market.p1h (keyed on (item_id, "timestamp")).

Rows come back as dicts. "timestamp" is a naive datetime in US/Eastern local time
(stored as timestamptz); for 5min/1h it is the start of the price window.
"""

from psycopg2 import sql

LOCAL_TZ = "US/Eastern"

TABLE_TYPES = ("latest", "5min", "1h")

_MARKET_TABLES = {"latest": "latest", "5min": "p5min", "1h": "p1h"}

_COLUMNS = {
    "latest": ("high", "highTime", "low", "lowTime"),
    "5min": ("avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume"),
    "1h": ("avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume"),
}


def _query(table_type: str, with_range: bool, descending: bool, with_limit: bool) -> sql.Composed:
    if table_type not in TABLE_TYPES:
        raise ValueError(f"table_type must be one of {TABLE_TYPES}, got '{table_type}'")
    tz = sql.Literal(LOCAL_TZ)
    where = sql.SQL("t.item_id = %(item_id)s")
    if with_range:
        # naive bounds are local wall time; compare against the raw timestamptz column
        where = sql.SQL(
            '{} AND t."timestamp" > (%(start)s::timestamp AT TIME ZONE {tz})'
            ' AND t."timestamp" < (%(end)s::timestamp AT TIME ZONE {tz})'
        ).format(where, tz=tz)
    # WHERE/ORDER BY use the raw column so TimescaleDB can scan chunks in order.
    return sql.SQL(
        'SELECT (t."timestamp" AT TIME ZONE {tz}) AS "timestamp", {cols} '
        "FROM market.{table} AS t WHERE {where} "
        'ORDER BY t."timestamp" {order}{limit}'
    ).format(
        tz=tz,
        cols=sql.SQL(", ").join(sql.SQL("t.") + sql.Identifier(c) for c in _COLUMNS[table_type]),
        table=sql.Identifier(_MARKET_TABLES[table_type]),
        where=where,
        order=sql.SQL("DESC" if descending else "ASC"),
        limit=sql.SQL(" LIMIT %(limit)s") if with_limit else sql.SQL(""),
    )


def fetch_latest_prices(cursor, item_id: int, table_type: str, limit: int = 3) -> list[dict]:
    """Newest `limit` rows for one item, newest first."""
    query = _query(table_type, with_range=False, descending=True, with_limit=True)
    cursor.execute(query, {"item_id": int(item_id), "limit": int(limit)})
    return [dict(r) for r in cursor.fetchall()]


def fetch_prices_between(cursor, item_id: int, table_type: str, start, end,
                         descending: bool = True) -> list[dict]:
    """
    Rows for one item with start < timestamp < end. `start`/`end` are naive
    datetimes in US/Eastern local time (as produced by
    item_properties.prepare_datetime_for_timestamp_column).
    """
    query = _query(table_type, with_range=True, descending=descending, with_limit=False)
    cursor.execute(query, {"item_id": int(item_id), "start": start, "end": end})
    return [dict(r) for r in cursor.fetchall()]
