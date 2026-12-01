-- One-time migration procedures used on 2026-12-01 to move legacy prices.* data into market.*.
-- Kept for reference; already applied. Cut-over T (dual-write start) = 2026-12-01 00:07:02.240085 US/Eastern.
--
--   CALL market.backfill_from_legacy('2026-12-01 00:07:02.240085');
--     latest: last 30 days before T, consecutive repeats dropped
--     5min:   window = floor5(poll - 10 min);   1h: (superseded, see below)
--     resumable via market._backfill_progress
--
--   CALL market.fix_backfilled_windows('2026-12-01 00:07:02.240085');
--     removes windows mislabeled by late polls (consecutive identical legacy rows);
--     resumable via market._fix_progress
--
-- The 1h backfill was discarded afterwards (the API's hourly lag varies 1.5-2.5 h, so poll
-- time cannot date a window) and replaced by exact data: maintenance/refetch_1h.py.

CREATE TABLE IF NOT EXISTS market._backfill_progress (
  tbl text PRIMARY KEY, kind text NOT NULL, rows_out bigint NOT NULL, done_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS market._fix_progress (
  tbl text PRIMARY KEY, kind text NOT NULL, deleted bigint NOT NULL, done_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE PROCEDURE market.backfill_from_legacy(IN t_cutover timestamp without time zone)
 LANGUAGE plpgsql
AS $procedure$
DECLARE
  r        record;
  n        bigint;
  done     int := 0;
  lo       timestamp := t_cutover - interval '30 days';
BEGIN
  SET LOCAL synchronous_commit = off;
  FOR r IN
    SELECT t.tablename,
           split_part(t.tablename, '_', 1)::int AS item_id,
           split_part(t.tablename, '_', 2)      AS kind
    FROM pg_tables t
    WHERE t.schemaname = 'prices'
      AND NOT EXISTS (SELECT 1 FROM market._backfill_progress p WHERE p.tbl = t.tablename)
    ORDER BY CASE split_part(t.tablename, '_', 2) WHEN '1h' THEN 1 WHEN 'latest' THEN 2 ELSE 3 END,
             t.tablename
  LOOP
    IF r.kind = 'latest' THEN
      -- last 30 days before T, consecutive repeats of (highTime, lowTime) dropped
      EXECUTE format($q$
        INSERT INTO market.latest ("timestamp", item_id, high, "highTime", low, "lowTime")
        SELECT ts AT TIME ZONE 'US/Eastern', %s, high::bigint, "highTime"::bigint, low::bigint, "lowTime"::bigint
        FROM (
          SELECT timestamp AS ts, high, "highTime", low, "lowTime",
                 lag("highTime") OVER w AS lh, lag("lowTime") OVER w AS ll,
                 row_number()    OVER w AS rn
          FROM prices.%I
          WHERE timestamp >= $1 AND timestamp < $2
          WINDOW w AS (ORDER BY timestamp)
        ) x
        WHERE rn = 1 OR ("highTime", "lowTime") IS DISTINCT FROM (lh, ll)
        ON CONFLICT DO NOTHING$q$, r.item_id, r.tablename)
      USING lo, t_cutover;

    ELSIF r.kind = '5min' THEN
      -- poll time P holds the window starting at floor5(P - 10 min)
      EXECUTE format($q$
        INSERT INTO market.p5min ("timestamp", item_id, "avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume")
        SELECT date_bin('5 minutes', timestamp - interval '10 minutes', timestamp '2000-01-01') AT TIME ZONE 'US/Eastern',
               %s, "avgHighPrice"::bigint, "highPriceVolume"::bigint, "avgLowPrice"::bigint, "lowPriceVolume"::bigint
        FROM prices.%I
        WHERE timestamp < $1
        ORDER BY timestamp
        ON CONFLICT DO NOTHING$q$, r.item_id, r.tablename)
      USING t_cutover;

    ELSIF r.kind = '1h' THEN
      -- poll time P holds the window starting at floor_hour(P - 90 min)
      EXECUTE format($q$
        INSERT INTO market.p1h ("timestamp", item_id, "avgHighPrice", "highPriceVolume", "avgLowPrice", "lowPriceVolume")
        SELECT date_trunc('hour', timestamp - interval '90 minutes') AT TIME ZONE 'US/Eastern',
               %s, "avgHighPrice"::bigint, "highPriceVolume"::bigint, "avgLowPrice"::bigint, "lowPriceVolume"::bigint
        FROM prices.%I
        WHERE timestamp < $1
        ORDER BY timestamp
        ON CONFLICT DO NOTHING$q$, r.item_id, r.tablename)
      USING t_cutover;
    ELSE
      RAISE EXCEPTION 'unexpected table %', r.tablename;
    END IF;

    GET DIAGNOSTICS n = ROW_COUNT;
    INSERT INTO market._backfill_progress (tbl, kind, rows_out) VALUES (r.tablename, r.kind, n);
    COMMIT;
    SET LOCAL synchronous_commit = off;

    done := done + 1;
    IF done % 250 = 0 THEN
      RAISE NOTICE '% tables done (last: %) at %', done, r.tablename, clock_timestamp();
    END IF;
  END LOOP;
  RAISE NOTICE 'backfill finished: % tables this run', done;
END
$procedure$;


CREATE OR REPLACE PROCEDURE market.fix_backfilled_windows(IN t_cutover timestamp without time zone)
 LANGUAGE plpgsql
AS $procedure$
DECLARE
  r record; n bigint; done int := 0;
  mkt text; win_expr text; late_expr text; max_gap interval; fkind text;
BEGIN
  SET LOCAL synchronous_commit = off;
  FOR r IN
    SELECT t.tablename, split_part(t.tablename, '_', 1)::int AS item_id, split_part(t.tablename, '_', 2) AS kind
    FROM pg_tables t
    WHERE t.schemaname = 'prices' AND t.tablename ~ '_(5min|1h)$'
      AND NOT EXISTS (SELECT 1 FROM market._fix_progress p WHERE p.tbl = t.tablename)
    ORDER BY 3, 1
  LOOP
    IF r.kind = '5min' THEN
      mkt := 'p5min'; fkind := 'p5min'; max_gap := interval '6 minutes';
      win_expr  := $e$date_bin('5 minutes', %s - interval '10 minutes', timestamp '2000-01-01')$e$;
      late_expr := $e$(extract(second from %1$s) >= 10 OR extract(minute from %1$s)::int %% 5 <> 0)$e$;
    ELSE
      mkt := 'p1h'; fkind := 'p1h'; max_gap := interval '90 minutes';
      win_expr  := $e$date_trunc('hour', %s - interval '90 minutes')$e$;
      late_expr := $e$(extract(minute from %1$s)::int NOT IN (30, 31))$e$;
    END IF;

    EXECUTE format($q$
      WITH x AS (
        SELECT timestamp AS ts, lead(timestamp) OVER w AS nts,
               "avgHighPrice"::bigint AS ah, "highPriceVolume"::bigint AS hv,
               "avgLowPrice"::bigint AS al, "lowPriceVolume"::bigint AS lv,
               ("avgHighPrice"::bigint, "highPriceVolume"::bigint, "avgLowPrice"::bigint, "lowPriceVolume"::bigint)
                 IS NOT DISTINCT FROM
               (lead("avgHighPrice"::bigint) OVER w, lead("highPriceVolume"::bigint) OVER w,
                lead("avgLowPrice"::bigint) OVER w, lead("lowPriceVolume"::bigint) OVER w) AS same_next
        FROM prices.%1$I WHERE timestamp < $1
        WINDOW w AS (ORDER BY timestamp)
      ),
      drops AS (
        SELECT DISTINCT (%2$s) AT TIME ZONE 'US/Eastern' AS win, ah, hv, al, lv
        FROM (
          SELECT CASE WHEN %3$s AND NOT %4$s THEN ts ELSE nts END AS dts, ah, hv, al, lv
          FROM x WHERE same_next AND nts - ts < $2
        ) d
      )
      DELETE FROM market.%5$I m
      USING drops d
      WHERE m.item_id = %6$s AND m."timestamp" = d.win
        AND (m."avgHighPrice", m."highPriceVolume", m."avgLowPrice", m."lowPriceVolume")
            IS NOT DISTINCT FROM (d.ah, d.hv, d.al, d.lv)
        AND NOT EXISTS (SELECT 1 FROM market.fetched_windows f WHERE f.kind = %7$L AND f."timestamp" = d.win)
      $q$,
      r.tablename,
      format(win_expr, 'dts'),
      format(late_expr, 'ts'),
      format(late_expr, 'nts'),
      mkt, r.item_id, fkind)
    USING t_cutover, max_gap;

    GET DIAGNOSTICS n = ROW_COUNT;
    INSERT INTO market._fix_progress (tbl, kind, deleted) VALUES (r.tablename, r.kind, n);
    COMMIT;
    SET LOCAL synchronous_commit = off;
    done := done + 1;
    IF done % 500 = 0 THEN RAISE NOTICE '% tables done (last %) at %', done, r.tablename, clock_timestamp(); END IF;
  END LOOP;
  RAISE NOTICE 'fix finished: % tables this run', done;
END
$procedure$;


