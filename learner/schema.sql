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
  event_type text NOT NULL CHECK (event_type IN ('session_start','mode_selected')),
  source text CHECK (source IN ('diagnosis','sprint')),
  occurred_at_utc timestamptz NOT NULL DEFAULT now(),
  received_at_utc timestamptz NOT NULL DEFAULT now(),
  platform text NOT NULL DEFAULT 'web',
  origin text NOT NULL DEFAULT 'local_manual',
  schema_version integer NOT NULL DEFAULT 1,
  CHECK ((event_type='session_start') = (source IS NULL))
);
CREATE INDEX IF NOT EXISTS session_events ON events(session_id,seq);
