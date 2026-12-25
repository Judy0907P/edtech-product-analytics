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

-- Phase 1B. Keep the last selection separate from the event history.
CREATE TABLE IF NOT EXISTS attempts (
  attempt_id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES learners,
  session_id uuid NOT NULL,
  source text NOT NULL CHECK (source IN ('diagnosis','sprint')),
  bundle_id text NOT NULL,
  answers jsonb NOT NULL DEFAULT '{}',
  score integer CHECK (score BETWEEN 0 AND 3)
);
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='events'::regclass
                 AND conname='practice_actions') THEN
    ALTER TABLE events DROP CONSTRAINT IF EXISTS events_event_type_check,
                       DROP CONSTRAINT IF EXISTS events_action_type_check;
    ALTER TABLE events ADD CONSTRAINT practice_actions CHECK (
      (action_type IN ('session_start','mode_selected') AND attempt_id IS NULL
       AND item_id IS NULL AND user_answer IS NULL)
      OR (attempt_id IS NOT NULL AND item_id IS NOT NULL AND (
        (action_type IN ('enter','submit') AND user_answer IS NULL)
        OR (action_type='respond' AND user_answer IS NOT NULL AND user_answer IN ('a','b','c','d'))
      ))
    ), ADD FOREIGN KEY (attempt_id) REFERENCES attempts;
  END IF;
END $$;

-- A submitted bundle can have several explanation visits and fresh retries.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_attribute WHERE attrelid='attempts'::regclass
                 AND attname='retry_of' AND NOT attisdropped) THEN
    ALTER TABLE attempts ADD COLUMN retry_of uuid REFERENCES attempts,
      ADD COLUMN open_explanation text,
      DROP CONSTRAINT attempts_source_check,
      ADD CHECK (source IN ('diagnosis','sprint','review'));
    ALTER TABLE events DROP CONSTRAINT events_source_check,
      ADD CHECK (source IN ('diagnosis','sprint','review')),
      DROP CONSTRAINT practice_actions,
      ADD CONSTRAINT practice_actions CHECK (
        (action_type IN ('session_start','mode_selected') AND attempt_id IS NULL
         AND item_id IS NULL AND user_answer IS NULL)
        OR (attempt_id IS NOT NULL AND item_id IS NOT NULL AND (
          (action_type IN ('enter','submit') AND item_id LIKE 'b%' AND user_answer IS NULL)
          OR (action_type IN ('enter','quit') AND item_id LIKE 'e%' AND user_answer IS NULL)
          OR (action_type='respond' AND item_id LIKE 'q%' AND user_answer IS NOT NULL
              AND user_answer IN ('a','b','c','d'))
        ))
      );
    DROP INDEX IF EXISTS attempt_boundaries;
  END IF;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS bundle_boundaries ON events(attempt_id, action_type)
  WHERE action_type IN ('enter','submit') AND item_id LIKE 'b%';

-- Lecture visits are independent of attempts. Listening uses its bundle ID.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='events'::regclass
                 AND conname='media_actions') THEN
    ALTER TABLE events DROP CONSTRAINT events_source_check,
      ADD CHECK (source IN ('diagnosis','sprint','review','archive')),
      ADD CONSTRAINT media_actions CHECK (
        (cursor_time IS NOT NULL) = (action_type IN ('play_audio','pause_audio','play_video','pause_video'))
      );
  END IF;
END $$;

-- Keep each question's crossed-out choices separate from the scored answers.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_attribute WHERE attrelid='attempts'::regclass
                 AND attname='eliminated' AND NOT attisdropped) THEN
    ALTER TABLE attempts ADD COLUMN eliminated jsonb NOT NULL DEFAULT '{}';
  END IF;
END $$;

-- KT4 commerce rows have no learning source or device attribution.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='events'::regclass
                 AND conname='event_context') THEN
    ALTER TABLE events ALTER COLUMN platform DROP NOT NULL,
      DROP CONSTRAINT events_check,
      ADD CONSTRAINT event_context CHECK (
        (source IS NULL) = (action_type IN ('session_start','pay','refund','enroll_coupon'))
        AND (platform IS NULL) = (action_type IN ('pay','refund','enroll_coupon'))
      );
    ALTER TABLE events DROP CONSTRAINT practice_actions,
      ADD CONSTRAINT practice_actions CHECK (
        (action_type IN ('pay','refund','enroll_coupon') AND attempt_id IS NULL
          AND user_answer IS NULL AND item_id IS NOT NULL AND
          CASE WHEN action_type='enroll_coupon' THEN item_id='c29' ELSE item_id IN ('p89','p17') END)
        OR (action_type IN ('session_start','mode_selected') AND attempt_id IS NULL
         AND item_id IS NULL AND user_answer IS NULL)
        OR (attempt_id IS NULL AND source='archive' AND item_id IS NOT NULL AND item_id LIKE 'l%'
          AND action_type IN ('enter','quit','play_video','pause_video') AND user_answer IS NULL)
        OR (attempt_id IS NOT NULL AND item_id IS NOT NULL AND (
          (action_type IN ('enter','submit','play_audio','pause_audio') AND item_id LIKE 'b%' AND user_answer IS NULL)
          OR (action_type IN ('enter','quit') AND item_id LIKE 'e%' AND user_answer IS NULL)
          OR (action_type IN ('respond','erase_choice','undo_erase_choice')
              AND item_id LIKE 'q%' AND user_answer IN ('a','b','c','d') AND user_answer IS NOT NULL)
        ))
      );
  END IF;
END $$;

-- Each simulated transaction has exactly one event, written in the same transaction.
CREATE TABLE IF NOT EXISTS pass_transactions (
  transaction_id uuid PRIMARY KEY REFERENCES events(event_id),
  user_id uuid NOT NULL REFERENCES learners,
  action_type text NOT NULL CHECK (action_type IN ('pay','refund','enroll_coupon')),
  item_id text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz,
  refund_of uuid UNIQUE REFERENCES pass_transactions(transaction_id),
  CHECK ((action_type='refund') = (refund_of IS NOT NULL)),
  CHECK ((action_type='refund') = (expires_at IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS coupon_once ON pass_transactions(user_id,item_id)
  WHERE action_type='enroll_coupon';
CREATE INDEX IF NOT EXISTS member_history ON pass_transactions(user_id,created_at);
