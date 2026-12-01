#!/opt/alice/.venv/bin/python3

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent  # alice/
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from src.util.independant_logger import Logger
from src.util.sql_helper import (
    init_psql_connection,
    create_cursor,
    add_update_record,
    ensure_table_exists,
    guess_column_type,
    add_pk_constraint,
)
from src.osrs.get_item_data import WikiDataGetter
from functools import wraps
from datetime import datetime
import psycopg2.errors as psql_errors

log = Logger(
    log_name="PriceOSRSItems",
    log_dir=ROOT_DIR / "logs",
    log_file="price_osrs_items.log",
).get_logger()
DB_NAME = "osrs"
SCHEMA_NAME = "prices"
PK = "timestamp"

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
        # Each row is committed individually; don't wait for an fsync per commit.
        # Worst case on a crash is losing the last fraction of a second of prices.
        cursor.execute("SET synchronous_commit TO off")
        conn.commit()
        try:
            return func(conn, cursor, *args, **kwargs)
        finally:
            cursor.close()
            conn.close()

    return wrapper


def create_data_columns(records: dict) -> list[dict]:
    """
    Creates data columns from the provided records by inferring the column types.
    Args:
        records (dict): Dictionary of records to analyze for column creation.
    Returns:
        list[dict]: A dictionary with column names as keys and their inferred types as values.
    """
    log.info("Creating data columns from records.")
    if not records:
        log.error("No records provided to create_data_columns.")
        return [{}]

    columns = [{"name": PK, "type": "TIMESTAMP"}]
    recorded_keys = [PK]
    for item_id, record in records.items():
        for key, value in record.items():
            if key not in recorded_keys:
                col_type = guess_column_type(value)
                column_kit = {"name": key, "type": col_type}
                columns.append(column_kit)
                recorded_keys.append(key)
    log.info(f"Found columns from records: {columns}")
    return columns


def validate_tables(
    conn, cursor, table_name_mod: str, columns: dict, records: dict
) -> tuple[list, list]:
    validated_tables = []
    invalid_tables = []
    table_name_list = [str(record_id)+table_name_mod for record_id in records.keys()]
    log.info(f"Validating table structure for {table_name_list}.")
    for record_id, record in records.items():
        table_name = str(record_id)+table_name_mod
        validated = ensure_table_exists(
            cursor=cursor,
            connection=conn,
            database=DB_NAME,
            log=log,
            schema_name=SCHEMA_NAME,
            table_name=table_name,
            columns=columns,
        )
        if not validated:
            invalid_tables.append(table_name)
            log.error(f"Failed to validate table structure for {table_name}.")
            continue

        validated = add_pk_constraint(
            cursor=cursor,
            connection=conn,
            database=DB_NAME,
            schema_name=SCHEMA_NAME,
            table_name=table_name,
            pk_column=PK,
            constraint_name=f"pk_{str(table_name)}_constraint",
        )
        if not validated:
            invalid_tables.append(table_name)
            log.error(f"Failed to validate table structure for (table_name).")
            continue
        validated_tables.append(table_name)
        continue

    log.info(f"Validation complete. Failed tables: {invalid_tables}")
    return validated_tables, invalid_tables


def update_records(conn, cursor, records: list[dict], table_name: str, **kwargs) -> bool:
    """
    Writes records inside the caller's open transaction (no commit here).
    Each row is guarded by a savepoint so a failing row only discards itself.
    Returns True if every record was written.
    """
    name_mod = kwargs.get("name_mod", "")
    all_ok = True
    for record in records:
        now = datetime.now()
        column_names, column_values = [PK], [now]
        for key, value in record.items():
            column_names.append(str(key))
            column_values.append(value)
        if not column_names or not column_values:
            continue
        if len(column_names) != len(column_values):
            log.error(
                "Column names and values not equal length for table: " + table_name
            )
            continue
        cursor.execute("SAVEPOINT row_sp")
        try:
            add_update_record(
                cursor=cursor,
                connection=conn,
                database=DB_NAME,
                schema=SCHEMA_NAME,
                table=table_name,
                columns=column_names,
                values=column_values,
                conflict_target=PK,
                commit=False,
            )
            cursor.execute("RELEASE SAVEPOINT row_sp")
        except (psql_errors.UndefinedTable, psql_errors.UndefinedColumn) as e:
            cursor.execute("ROLLBACK TO SAVEPOINT row_sp")
            if not kwargs.get("retry", True):
                log.error(f"Table/column missing for {table_name} and retry disabled: {e}")
                all_ok = False
                continue
            log.warning(f"Table/column missing for {table_name}: {e}")
            # Table creation helpers commit/rollback on their own; flush pending
            # rows first so they can't be discarded by that.
            conn.commit()
            if not retry_update_record(conn, cursor, record, table_name, name_mod):
                all_ok = False
        except Exception as e:
            cursor.execute("ROLLBACK TO SAVEPOINT row_sp")
            log.error(f"Failed to add/update record in {table_name}: {e}")
            all_ok = False
            continue
    return all_ok


def retry_update_record(conn, cursor, record, table_name, name_mod) -> bool:
    item_id = table_name.rsplit("_", 1)[0]
    temp_record = {item_id: record}
    columns = create_data_columns(temp_record)
    if not columns:
        log.error(f"Failed to create columns for {item_id}.")
        return False

    valid_tables, failed_tables = validate_tables(
        conn=conn,
        cursor=cursor,
        table_name_mod=name_mod,
        columns=columns,
        records=temp_record,
    )
    if failed_tables:
        log.error(f"Failed to create table for {item_id}: {failed_tables}")
        return False
    log.info(f"Retrying to add record for {item_id} after creating table.")
    return update_records(conn, cursor, [record], table_name, retry=False)


# --- market.* hypertables (Phase 4: one statement per endpoint) -------------
#
# market.latest_state holds the last stored (highTime, lowTime) per item. The
# latest-prices statement upserts it, and only rows whose trade times changed
# come back from RETURNING and land in market.latest. Those returned ids are
# also what the legacy per-item tables get (dual-write until readers move).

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

# Gap-filler: windows written are recorded in market.fetched_windows; after each
# run, windows missing within the lookback are fetched by timestamp (oldest first,
# capped per run to stay polite to the wiki API). market.* only.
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


def _column(records: dict, ids: list, key: str) -> list:
    return [records[i].get(key) for i in ids]


def write_market_latest(cursor, records: dict) -> set:
    """Writes changed items to market.latest; returns the set of changed API ids."""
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
    return {str(r["item_id"]) for r in cursor.fetchall()}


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


def get_latest_prices() -> list[dict]:
    return wiki_getter.get_data(endpoint="latest_prices")


def get_5min_prices() -> list[dict]:
    return wiki_getter.get_data(endpoint="5min_prices")


def get_1hr_prices() -> list[dict]:
    return wiki_getter.get_data(endpoint="1h_prices")


@init_connection
def update_prices(*args, **kwargs):
    conn = args[0]
    cursor = args[1]
    no_validate = kwargs.get("no_validate", False)

    get_map = {
        "update_latest_prices": get_latest_prices,
        "update_5min_prices": get_5min_prices,
        "update_1h_prices": get_1hr_prices,
    }

    table_mod_map = {
        "update_latest_prices": "_latest",
        "update_5min_prices": "_5min",
        "update_1h_prices": "_1h",
    }

    for update_key, update_func in get_map.items():
        if not kwargs.get(update_key, False):
            log.info(f"Skipping {update_key} as per arguments.")
            continue
        response = update_func()
        records = response.get("data", {})
        log.info(f"Updating {update_key}.")
        if not records:
            log.warning(f"No records to update for {update_key}.")
            continue

        # Validate tables if needed
        if not no_validate:
            log.info(f"Validating tables for {update_key}.")
            columns = create_data_columns(records)
            if not columns:
                log.error(f"Failed to create columns for {update_key}.")
                continue

            valid_tables, failed_tables = validate_tables(
                conn=conn,
                cursor=cursor,
                table_name_mod=table_mod_map[update_key],
                columns=columns,
                records=records,
            )
            if failed_tables:
                log.error(f"Failed to validate tables: {failed_tables}")
                continue

        # market.* first: one statement per endpoint. For latest prices this
        # also decides which items changed (W2); the legacy write follows it.
        to_write = records
        gap_fill_from = None  # newest window written this run, if the market write succeeded
        try:
            if update_key == "update_latest_prices":
                changed = write_market_latest(cursor, records)
                to_write = {i: rec for i, rec in records.items() if str(i) in changed}
                log.info(
                    f"market.latest: {len(changed)}/{len(records)} items changed; "
                    f"skipping {len(records) - len(changed)} unchanged."
                )
            else:
                window_ts = response.get("timestamp")
                if window_ts is None:
                    raise ValueError("API response has no window 'timestamp'")
                n = write_market_window(cursor, update_key, records, window_ts)
                cursor.execute(
                    RECORD_WINDOW_SQL,
                    (MARKET_WINDOW_TABLES[update_key], window_ts, n, "poll"),
                )
                gap_fill_from = window_ts
                log.info(
                    f"market.{MARKET_WINDOW_TABLES[update_key]}: {n} rows upserted "
                    f"for window {datetime.fromtimestamp(window_ts)}."
                )
        except Exception as e:
            # Keep the legacy tables (current readers) fed even if market.* fails;
            # without the changed set, latest falls back to writing every item.
            conn.rollback()
            to_write = records
            log.error(f"Failed market write for {update_key}; legacy-only this run: {e}")

        # Legacy per-item tables (dual-write until readers use market.*).
        log.info(f"Updating records for {update_key}.")
        written = []
        for item_id, record in to_write.items():
            table_name = str(item_id) + table_mod_map[update_key]
            try:
                ok = update_records(
                    conn=conn,
                    cursor=cursor,
                    records=[record],
                    table_name=table_name,
                    name_mod=table_mod_map[update_key],
                )
                if ok:
                    written.append(item_id)
            except Exception as e:
                log.error(f"Failed to update {update_key} for {item_id}: {e}")
                continue

        if len(written) != len(to_write):
            log.warning(
                f"Legacy write for {update_key}: {len(to_write) - len(written)} "
                f"of {len(to_write)} rows failed (market.* is unaffected)."
            )

        # W3: one commit for market.* and legacy rows together.
        try:
            conn.commit()
        except Exception as e:
            conn.rollback()
            log.error(f"Failed to commit {update_key}: {e}")
            continue
        log.info(f"{update_key} updated successfully ({len(written)} rows written).")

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
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip table validation before updating prices.",
        default=False,
    )
    parser.add_argument(
        "--update-latest-prices",
        action="store_true",
        help="Update latest prices.",
        default=False,
    )
    parser.add_argument(
        "--update-5min-prices",
        action="store_true",
        help="Update 5 minute prices.",
        default=False,
    )
    parser.add_argument(
        "--update-1h-prices",
        action="store_true",
        help="Update 1 hour prices.",
        default=False,
    )

    return parser.parse_args()


def main():
    args = argsparser()
    log.info("Starting OSRS item price update script.")
    update_prices(
        no_validate=args.no_validate,
        update_latest_prices=args.update_latest_prices,
        update_5min_prices=args.update_5min_prices,
        update_1h_prices=args.update_1h_prices,
    )


if __name__ == "__main__":
    main()
