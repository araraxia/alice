"""One-off: re-fetch exact 1h windows from the OSRS wiki prices API into market.p1h.

Resumable: windows already in market.fetched_windows (kind='p1h') are skipped.
Polite: one request at a time, DELAY seconds apart, stops on repeated errors.
"""
import json
import sys
import time
from datetime import datetime, timezone

import psycopg2
import requests

CONF = "/mnt/ssd/opt/alice/conf"
URL = "https://prices.runescape.wiki/api/v1/osrs/1h"
START = int(datetime(2025, 9, 15, 4, 0, tzinfo=timezone.utc).timestamp())  # 2025-09-15 00:00 EDT
DELAY = 2.0
MAX_CONSECUTIVE_ERRORS = 5

UPSERT = """
INSERT INTO market.p1h ("timestamp", item_id, "avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume")
SELECT to_timestamp(%(ts)s), * FROM unnest(%(ids)s::int[], %(ah)s::bigint[], %(hv)s::bigint[], %(al)s::bigint[], %(lv)s::bigint[])
ON CONFLICT (item_id, "timestamp") DO UPDATE SET
    "avgHighPrice" = EXCLUDED."avgHighPrice", "highPriceVolume" = EXCLUDED."highPriceVolume",
    "avgLowPrice" = EXCLUDED."avgLowPrice", "lowPriceVolume" = EXCLUDED."lowPriceVolume"
"""
RECORD = """
INSERT INTO market.fetched_windows (kind, "timestamp", rows, source)
VALUES ('p1h', to_timestamp(%s), %s, 'refetch')
ON CONFLICT (kind, "timestamp") DO NOTHING
"""


def log(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def main():
    cred = json.load(open(f"{CONF}/cred/psql.json"))
    headers = json.load(open(f"{CONF}/osrs_wiki_headers.json"))
    conn = psycopg2.connect(dbname="osrs", user=cred["user"], password=cred["password"],
                            host=cred["ip"], port=cred["port"])
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute("SET synchronous_commit TO off")

    # newest window to fill: one hour before the oldest window the live job/gap-filler already covers
    # (only live-job windows count here; this script's own 'refetch' rows must not move the end)
    cur.execute("SELECT extract(epoch FROM min(\"timestamp\"))::bigint FROM market.fetched_windows "
                "WHERE kind = 'p1h' AND source IN ('poll', 'gap-fill')")
    end = cur.fetchone()[0] - 3600
    cur.execute(
        """SELECT extract(epoch FROM w)::bigint FROM generate_series(to_timestamp(%s), to_timestamp(%s), interval '1 hour') w
           WHERE NOT EXISTS (SELECT 1 FROM market.fetched_windows f WHERE f.kind = 'p1h' AND f."timestamp" = w)
           ORDER BY w""",
        (START, end),
    )
    todo = [r[0] for r in cur.fetchall()]
    conn.commit()
    log(f"{len(todo)} windows to fetch ({datetime.fromtimestamp(todo[0]) if todo else '-'} .. "
        f"{datetime.fromtimestamp(todo[-1]) if todo else '-'})")

    session = requests.Session()
    session.headers.update(headers)
    errors = 0
    total_rows = 0
    for i, ts in enumerate(todo, 1):
        try:
            resp = session.get(URL, params={"timestamp": ts}, timeout=30)
            resp.raise_for_status()
            body = resp.json()
            if body.get("timestamp") != ts:
                raise ValueError(f"API returned window {body.get('timestamp')} for {ts}")
            data = body.get("data", {})
            ids = list(data.keys())
            if ids:
                cur.execute(UPSERT, {
                    "ts": ts,
                    "ids": [int(i_) for i_ in ids],
                    "ah": [data[i_].get("avgHighPrice") for i_ in ids],
                    "hv": [data[i_].get("highPriceVolume") for i_ in ids],
                    "al": [data[i_].get("avgLowPrice") for i_ in ids],
                    "lv": [data[i_].get("lowPriceVolume") for i_ in ids],
                })
            cur.execute(RECORD, (ts, len(ids)))
            conn.commit()
            total_rows += len(ids)
            errors = 0
        except Exception as e:
            conn.rollback()
            errors += 1
            log(f"ERROR window {datetime.fromtimestamp(ts)}: {e}")
            if errors >= MAX_CONSECUTIVE_ERRORS:
                log("Too many consecutive errors; stopping (re-run to resume).")
                sys.exit(1)
            time.sleep(DELAY * 5)
            continue
        if i % 250 == 0:
            log(f"{i}/{len(todo)} windows, {total_rows} rows (at {datetime.fromtimestamp(ts)})")
        time.sleep(DELAY)
    log(f"done: {len(todo)} windows, {total_rows} rows")


if __name__ == "__main__":
    main()
