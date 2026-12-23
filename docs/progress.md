# Project progress

[Project plan and working agreement](../EdTech_Product_Analytics_Project_Plan.md) · Add new sections only at the owner's request.

## Historical EdNet dashboard

All four KT archives and Contents passed ZIP integrity checks. The local
`dashboard.html` uses **297,915 KT4 learners and 131,441,538 events**.
The learning tab separately benchmarks **95,293,926 KT1 responses**.
KT2 and KT3 overlap with KT4 and are excluded from totals.

- **Behavior and funnel** — DAU, activation, practice depth, engagement, friction, retention, cohorts and device segments.
- **Learning** — adoption, resource journeys, media playback, revisions and accuracy by question part.
- **Monetization** — observed conversion, repeat purchases, refund matching and coupon use.

Prior checks passed with `python3 -B -m unittest discover -s tests` and `node tests/test_dashboard.js`
across three tabs and four device filters. Dates are shifted. First activity
stands in for signup. Missing prices and transaction IDs limit revenue
and refund analysis. Recorded entries cannot establish abandonment.

## Phase 1A · Pace English

Goal: trace a choice on the learner home page to a persistent local event.
Start with `sh learner/run.sh`, then open http://127.0.0.1:8765/.
On a fresh machine, create a Python 3.13 venv named .venv, run
`.venv/bin/pip install -r learner/requirements.lock` and create the separate
local PostgreSQL database with `createdb -h /tmp pace_learner_lab`.

The HTML page calls FastAPI directly. Local storage remembers the learner.
Tab session storage retains the session on refresh. Switching learners or
selecting New session starts a new session. Each action gets a UUID so
retrying the same event does not insert a second row. Both times use server
receipt time. Native session_start and mode_selected are local events only.

Check: switch profiles, choose each mode, refresh, expand the event details.
The chosen mode should remain selected with no duplicate session start.
The rollback-only command `.venv/bin/python -B -m learner.check` passed for
session ownership, retry, order and switching. HTTP GET / and /profiles
returned the page and four profiles. Browser refresh still needs manual review.

Use fictional names. Personas are labels without seeded histories, real
authentication or paid entitlements. No EdNet data or dashboard writes.
See Section 15 of the plan for the next decision.

## Event schema v2

PostgreSQL and the event inspector use KT4 names directly. The API returns
timestamp (Unix milliseconds), action_type, item_id, cursor_time, source,
user_answer and platform first. Local IDs, sequence, origin, schema version
and full-precision receipt time remain available. Session and mode events
are app-specific. Inapplicable fields remain NULL. No historical rows were
imported. Refresh previously open tabs to load the updated inspector.

The v1 migration verified 10 existing events before committing. Running
schema.sql twice preserved them. The rollback checks cover fresh tables,
event names, timestamp units, retries and session isolation.
