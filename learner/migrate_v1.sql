-- One-time verified upgrade for a running v1 installation.
\set ON_ERROR_STOP on
BEGIN;
LOCK TABLE events IN ACCESS EXCLUSIVE MODE;
CREATE TEMP TABLE expected ON COMMIT DROP AS
SELECT seq,event_id,user_id,session_id,event_type AS action_type,source,
       floor(extract(epoch FROM occurred_at_utc)*1000)::bigint AS "timestamp",
       received_at_utc,platform,origin FROM events;
\ir schema.sql
\ir schema.sql
DO $$
BEGIN
  IF (SELECT count(*) FROM events) <> (SELECT count(*) FROM expected)
     OR EXISTS (SELECT * FROM expected EXCEPT
         SELECT seq,event_id,user_id,session_id,action_type,source,"timestamp",
                received_at_utc,platform,origin FROM events WHERE schema_version=2)
  THEN RAISE EXCEPTION 'Migration failed event comparison'; END IF;
END $$;
SELECT count(*) AS verified_events FROM expected;
COMMIT;
