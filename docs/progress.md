# Phase 1A · Pace English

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
Next proposed slice 1B: one original bundle, edits, submission and event checks.
