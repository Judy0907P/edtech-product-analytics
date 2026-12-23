CREATE TABLE IF NOT EXISTS learners (
  user_id uuid PRIMARY KEY,
  name text NOT NULL,
  persona text NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id uuid UNIQUE NOT NULL,
  user_id uuid REFERENCES learners NOT NULL,
  session_id uuid NOT NULL,
  action_type text NOT NULL CHECK (action_type IN ('session_start','mode_selected')),
  source text CHECK (source IN ('diagnosis','sprint')),
  "timestamp" bigint NOT NULL DEFAULT floor(extract(epoch FROM now()) * 1000),
  item_id text,
  cursor_time bigint CHECK (cursor_time >= 0),
  user_answer text,
  attempt_id uuid,
  received_at_utc timestamptz NOT NULL DEFAULT now(),
  platform text NOT NULL DEFAULT 'web',
  origin text NOT NULL DEFAULT 'local_manual',
  schema_version integer NOT NULL DEFAULT 2,
  CHECK ((action_type='session_start') = (source IS NULL))
);
CREATE INDEX IF NOT EXISTS session_events ON events(session_id,seq);

-- Upgrade the original table once, inside the startup transaction.
DO $$
BEGIN
  IF EXISTS (SELECT FROM pg_attribute WHERE attrelid='events'::regclass
             AND attname='occurred_at_utc' AND NOT attisdropped) THEN
    ALTER TABLE events RENAME COLUMN event_type TO action_type;
    ALTER TABLE events RENAME COLUMN occurred_at_utc TO "timestamp";
    ALTER TABLE events ALTER COLUMN "timestamp" DROP DEFAULT;
    ALTER TABLE events ALTER COLUMN "timestamp" TYPE bigint
      USING floor(extract(epoch FROM "timestamp") * 1000)::bigint;
    ALTER TABLE events
      ALTER COLUMN "timestamp" SET DEFAULT floor(extract(epoch FROM now()) * 1000),
      ADD COLUMN item_id text,
      ADD COLUMN cursor_time bigint CHECK (cursor_time >= 0),
      ADD COLUMN user_answer text,
      ADD COLUMN attempt_id uuid,
      ALTER COLUMN schema_version SET DEFAULT 2;
    UPDATE events SET schema_version=2;
  END IF;
END $$;
