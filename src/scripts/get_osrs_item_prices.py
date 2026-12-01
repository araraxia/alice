#!/opt/alice/.venv/bin/python3
"""
Fetch OSRS item prices from the wiki prices API into the market.* hypertables.

- latest prices -> market.latest   (only items whose trade times changed; see latest_state)
- 5min averages -> market.p5min    (keyed on the API window start)
- 1h averages   -> market.p1h      (keyed on the API window start)

After each 5min/1h run, windows missing within a lookback period are re-fetched by
timestamp (gap-filler); every window written is recorded in market.fetched_windows.
Schema: maintenance/sql/001_market_schema.sql.
"""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent  # alice/
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from src.util.independant_logger import Logger
from src.util.sql_helper import init_psql_connection, create_cursor
from src.osrs.get_item_data import WikiDataGetter
from functools import wraps
from datetime import datetime

log = Logger(
    log_name="PriceOSRSItems",
    log_dir=ROOT_DIR / "logs",
    log_file="price_osrs_items.log",
).get_logger()
DB_NAME = "osrs"

wiki_getter = WikiDataGetter()


def init_connection(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        conn = init_psql_connection(db=DB_NAME)
        if not conn:
            log.error("Failed to establish database connection.")
            return
        cursor = create_cursor(conn)
        if not cursor:
            log.error("Failed to create database cursor.")
            conn.close()
            return
        # Don't wait for an fsync per commit; worst case on a crash is losing
        # the last fraction of a second of prices.
        cursor.execute("SET synchronous_commit TO off")
        conn.commit()
        try:
            return func(conn, cursor, *args, **kwargs)
        finally:
            cursor.close()
            conn.close()

    return wrapper


# market.latest_state holds the last stored (highTime, lowTime) per item. The
# statement upserts it, and only rows whose trade times changed come back from
# RETURNING and land in market.latest.
MARKET_LATEST_SQL = """
WITH incoming AS (
    SELECT * FROM unnest(%(ids)s::int[], %(high)s::bigint[], %(high_time)s::bigint[],
                         %(low)s::bigint[], %(low_time)s::bigint[])
        AS t(item_id, high, "highTime", low, "lowTime")
),
changed AS (
    INSERT INTO market.latest_state AS s (item_id, high, "highTime", low, "lowTime", "timestamp")
    SELECT item_id, high, "highTime", low, "lowTime", now() FROM incoming
    ON CONFLICT (item_id) DO UPDATE SET
        high = EXCLUDED.high, "highTime" = EXCLUDED."highTime",
        low = EXCLUDED.low, "lowTime" = EXCLUDED."lowTime",
        "timestamp" = EXCLUDED."timestamp"
    WHERE (s."highTime", s."lowTime") IS DISTINCT FROM (EXCLUDED."highTime", EXCLUDED."lowTime")
    RETURNING *
)
INSERT INTO market.latest ("timestamp", item_id, high, "highTime", low, "lowTime")
SELECT "timestamp", item_id, high, "highTime", low, "lowTime" FROM changed
RETURNING item_id
"""

MARKET_WINDOW_SQL = """
INSERT INTO market.{table} ("timestamp", item_id, "avgHighPrice", "highPriceVolume",
                            "avgLowPrice", "lowPriceVolume")
SELECT to_timestamp(%(window_ts)s), * FROM unnest(
    %(ids)s::int[], %(avg_high)s::bigint[], %(high_vol)s::bigint[],
    %(avg_low)s::bigint[], %(low_vol)s::bigint[])
ON CONFLICT (item_id, "timestamp") DO UPDATE SET
    "avgHighPrice" = EXCLUDED."avgHighPrice", "highPriceVolume" = EXCLUDED."highPriceVolume",
    "avgLowPrice" = EXCLUDED."avgLowPrice", "lowPriceVolume" = EXCLUDED."lowPriceVolume"
"""

MARKET_WINDOW_TABLES = {"update_5min_prices": "p5min", "update_1h_prices": "p1h"}

# Gap-filler: oldest missing windows first, capped per run to stay polite to the API.
GAP_FILL = {
    "update_5min_prices": {"endpoint": "5min_prices", "step": 300, "lookback": 2 * 3600},
    "update_1h_prices": {"endpoint": "1h_prices", "step": 3600, "lookback": 24 * 3600},
}
GAP_FILL_MAX_FETCHES = 6

RECORD_WINDOW_SQL = """
INSERT INTO market.fetched_windows (kind, "timestamp", rows, source)
VALUES (%s, to_timestamp(%s), %s, %s)
ON CONFLICT (kind, "timestamp") DO UPDATE SET
    rows = EXCLUDED.rows, source = EXCLUDED.source, fetched_at = now()
"""

MISSING_WINDOWS_SQL = """
SELECT extract(epoch FROM w)::bigint AS ts
FROM generate_series(to_timestamp(%(newest)s) - make_interval(secs => %(lookback)s),
                     to_timestamp(%(newest)s) - make_interval(secs => %(step)s),
                     make_interval(secs => %(step)s)) AS w
WHERE NOT EXISTS (SELECT 1 FROM market.fetched_windows f
                  WHERE f.kind = %(kind)s AND f."timestamp" = w)
ORDER BY w
LIMIT %(limit)s
"""


def _column(records: dict, ids: list, key: str) -> list:
    return [records[i].get(key) for i in ids]


def write_market_latest(cursor, records: dict) -> int:
    """Writes changed items to market.latest; returns how many changed."""
    ids = list(records.keys())
    cursor.execute(
        MARKET_LATEST_SQL,
        {
            "ids": [int(i) for i in ids],
            "high": _column(records, ids, "high"),
            "high_time": _column(records, ids, "highTime"),
            "low": _column(records, ids, "low"),
            "low_time": _column(records, ids, "lowTime"),
        },
    )
    return len(cursor.fetchall())


def write_market_window(cursor, update_key: str, records: dict, window_ts) -> int:
    """Upserts a 5min/1h window into market.p5min / market.p1h keyed on the API window start."""
    ids = list(records.keys())
    cursor.execute(
        MARKET_WINDOW_SQL.format(table=MARKET_WINDOW_TABLES[update_key]),
        {
            "window_ts": window_ts,
            "ids": [int(i) for i in ids],
            "avg_high": _column(records, ids, "avgHighPrice"),
            "high_vol": _column(records, ids, "highPriceVolume"),
            "avg_low": _column(records, ids, "avgLowPrice"),
            "low_vol": _column(records, ids, "lowPriceVolume"),
        },
    )
    return cursor.rowcount


def fill_window_gaps(conn, cursor, update_key: str, newest_ts: int) -> None:
    cfg = GAP_FILL[update_key]
    kind = MARKET_WINDOW_TABLES[update_key]
    cursor.execute(
        MISSING_WINDOWS_SQL,
        {
            "newest": newest_ts,
            "lookback": cfg["lookback"],
            "step": cfg["step"],
            "kind": kind,
            "limit": GAP_FILL_MAX_FETCHES,
        },
    )
    missing = [r["ts"] for r in cursor.fetchall()]
    conn.commit()
    for ts in missing:
        try:
            response = wiki_getter.get_data(endpoint=cfg["endpoint"], timestamp=ts)
            records = (response or {}).get("data", {})
            if response.get("timestamp") != ts:
                raise ValueError(f"API returned window {response.get('timestamp')}, asked for {ts}")
            n = write_market_window(cursor, update_key, records, ts) if records else 0
            cursor.execute(RECORD_WINDOW_SQL, (kind, ts, n, "gap-fill"))
            conn.commit()
            log.info(f"Gap-fill market.{kind}: window {datetime.fromtimestamp(ts)} -> {n} rows.")
        except Exception as e:
            conn.rollback()
            log.warning(f"Gap-fill market.{kind} window {datetime.fromtimestamp(ts)} failed: {e}")
            break


ENDPOINTS = {
    "update_latest_prices": "latest_prices",
    "update_5min_prices": "5min_prices",
    "update_1h_prices": "1h_prices",
}


@init_connection
def update_prices(conn, cursor, **kwargs):
    for update_key, endpoint in ENDPOINTS.items():
        if not kwargs.get(update_key, False):
            continue
        response = wiki_getter.get_data(endpoint=endpoint) or {}
        records = response.get("data", {})
        if not records:
            log.warning(f"No records to update for {update_key}.")
            continue

        gap_fill_from = None  # newest window written this run
        try:
            if update_key == "update_latest_prices":
                changed = write_market_latest(cursor, records)
                summary = f"market.latest: {changed}/{len(records)} items changed"
            else:
                window_ts = response.get("timestamp")
                if window_ts is None:
                    raise ValueError("API response has no window 'timestamp'")
                n = write_market_window(cursor, update_key, records, window_ts)
                kind = MARKET_WINDOW_TABLES[update_key]
                cursor.execute(RECORD_WINDOW_SQL, (kind, window_ts, n, "poll"))
                gap_fill_from = window_ts
                summary = f"market.{kind}: {n} rows for window {datetime.fromtimestamp(window_ts)}"
            conn.commit()
        except Exception as e:
            conn.rollback()
            log.error(f"Failed to write {update_key}: {e}")
            continue
        log.info(f"{update_key} updated successfully ({summary}).")

        if gap_fill_from is not None:
            try:
                fill_window_gaps(conn, cursor, update_key, gap_fill_from)
            except Exception as e:
                conn.rollback()
                log.warning(f"Gap-fill for {update_key} skipped: {e}")


def argsparser():
    import argparse

    parser = argparse.ArgumentParser(
        description="Update OSRS item prices in the database."
    )
    # Accepted for compatibility with older crontab lines; there is no table validation any more.
    parser.add_argument("--no-validate", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--update-latest-prices", action="store_true", help="Update latest prices."
    )
    parser.add_argument(
        "--update-5min-prices", action="store_true", help="Update 5 minute prices."
    )
    parser.add_argument(
        "--update-1h-prices", action="store_true", help="Update 1 hour prices."
    )
    return parser.parse_args()


def main():
    args = argsparser()
    log.info("Starting OSRS item price update script.")
    update_prices(
        update_latest_prices=args.update_latest_prices,
        update_5min_prices=args.update_5min_prices,
        update_1h_prices=args.update_1h_prices,
    )


if __name__ == "__main__":
    main()
