-- market.* schema for OSRS price history (PostgreSQL 17 + TimescaleDB 2.32, database "osrs").
-- Replaces the per-item tables prices."<item_id>_<latest|5min|1h>".
-- Run as a superuser; objects are owned by the application role "alice".
--
-- Prerequisites (postgresql.conf / conf.d):
--   shared_preload_libraries = 'timescaledb'
--   CREATE EXTENSION timescaledb;   -- in database osrs

CREATE SCHEMA IF NOT EXISTS market AUTHORIZATION alice;
SET ROLE alice;

-- Last stored (highTime, lowTime) per item; drives "only write changed rows" for latest prices.
CREATE TABLE market.latest_state (
  item_id     int PRIMARY KEY,
  high        bigint,
  "highTime"  bigint,
  low         bigint,
  "lowTime"   bigint,
  "timestamp" timestamptz NOT NULL
);

-- Latest instant-trade prices, one row per item per change (repeats are not stored).
CREATE TABLE market.latest (
  "timestamp" timestamptz NOT NULL,   -- poll time when this trade state was first seen
  item_id     int         NOT NULL,
  high        bigint,
  "highTime"  bigint,                 -- unix seconds of last instant-buy trade (from API)
  low         bigint,
  "lowTime"   bigint,
  PRIMARY KEY (item_id, "timestamp")
);

-- 5-minute and 1-hour averages, keyed on the API's window start.
-- Prices/volumes are bigint: some items exceed 2^31-1.
CREATE TABLE market.p5min (
  "timestamp"       timestamptz NOT NULL,
  item_id           int         NOT NULL,
  "avgHighPrice"    bigint,
  "highPriceVolume" bigint,
  "avgLowPrice"     bigint,
  "lowPriceVolume"  bigint,
  PRIMARY KEY (item_id, "timestamp")
);
CREATE TABLE market.p1h (LIKE market.p5min INCLUDING ALL);

-- Every 5min/1h window written, by whom: 'poll' (cron), 'gap-fill', 'refetch'.
CREATE TABLE market.fetched_windows (
  kind        text        NOT NULL,   -- 'p5min' | 'p1h'
  "timestamp" timestamptz NOT NULL,
  rows        int         NOT NULL,
  source      text        NOT NULL,
  fetched_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (kind, "timestamp")
);

-- Hypertables (no default time index: every query filters on item_id, the PK covers it)
SELECT create_hypertable('market.latest', by_range('timestamp', interval '1 day'),   create_default_indexes => false);
SELECT create_hypertable('market.p5min',  by_range('timestamp', interval '7 days'),  create_default_indexes => false);
SELECT create_hypertable('market.p1h',    by_range('timestamp', interval '30 days'), create_default_indexes => false);

-- Columnstore compression, segmented per item, newest first
ALTER TABLE market.latest SET (timescaledb.enable_columnstore = true, timescaledb.segmentby = 'item_id', timescaledb.orderby = '"timestamp" DESC');
ALTER TABLE market.p5min  SET (timescaledb.enable_columnstore = true, timescaledb.segmentby = 'item_id', timescaledb.orderby = '"timestamp" DESC');
ALTER TABLE market.p1h    SET (timescaledb.enable_columnstore = true, timescaledb.segmentby = 'item_id', timescaledb.orderby = '"timestamp" DESC');

CALL add_columnstore_policy('market.latest', after => interval '2 days');
CALL add_columnstore_policy('market.p5min',  after => interval '7 days');
CALL add_columnstore_policy('market.p1h',    after => interval '30 days');

-- Raw latest prices are kept 30 days; 5min/1h history is kept indefinitely.
SELECT add_retention_policy('market.latest', drop_after => interval '30 days');

RESET ROLE;
