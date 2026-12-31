# EdTech Product Analytics Lab · Engineering progress

This record covers the historical dashboard and Pace English through **Phase 1G** at commit `5322fd5`. The [project plan](../EdTech_Product_Analytics_Project_Plan.md) governs decisions and future scope. We add progress sections when the owner requests them. The [README](../README.md) covers installation.

## Where we are

We built the historical dashboard first to learn which actions we needed to capture in our own app. The numbered sections below follow the plan. The two systems still run independently.

| Checkpoint | What works | What remains |
| --- | --- | --- |
| [Phase 0](#phase-0) | Downloaded and checked five archives, inspected real events and selected sources | Complete the standalone event dictionary and remaining discovery notes |
| [Phase 1A](#phase-1a) | Switch learners, start sessions, select a mode and inspect saved events | Personas are fictional labels. There is no sign-in or entitlement enforcement |
| [Event schema v2](#schema-v2) | PostgreSQL and API responses use the seven KT4 names | Use the native CSV to retain local metadata |
| [Local app database](#local-db) | PostgreSQL stores Pace English profiles, current state and EdNet-like events | Historical EdNet rows stay outside this database |
| [Phase 1B](#phase-1b) | Answer three questions, revise choices, resume and submit once | Both modes use the same original bundle |
| [Phase 1C](#phase-1c) | Inspect answers, filter mistakes, open explanations and retry | Retry covers the full bundle. Review is scoped to the current result |
| [Phase 1D](#phase-1d) | Two narrated videos, a listening bundle, replay and playback positions | Seeking is visible indirectly. We cannot infer uninterrupted viewing |
| [Phase 1E](#phase-1e) | Eliminate and restore distractors in reading, listening and retries | Marks apply to one question within one attempt |
| [Phase 1F](#phase-1f) | Simulated subscriptions, refunds, coupon access and premium score history | No prices, real payments or automatic renewals |
| [Phase 1G](#phase-1g) | Inspect cross-session history, download three CSVs and replay seven synthetic journeys | One learner per snapshot. KT1 time covers the whole bundle |
| [Phase 2](#phase-2) | Three historical tabs, cohorts, device segmentation and a KT1 benchmark | Local app ingestion, source selection and formal metric documentation |
| [Later phases](#remaining-work) | Scope recorded in the plan | Local analytics, plus modeling, analyst tools and evaluation |

**How to read the tracking sections.** “EdNet-compatible” describes the KT4 column names and the matching actions we use. Phase 0 and Phase 2 read historical data. Phase 1 writes local events with `origin=local_manual`. The two local session actions are extensions. Phase 1G exports manual history or generates separate examples with `origin=synthetic`. Neither feeds the historical dashboard.

### How data moves

```text
Historical research
  KT4 + Contents → summarize each learner → counts.json ─────┐
  KT1 + Contents → benchmark by question part → benchmark.json ─┤
                                                            └→ dashboard.html
Local simulation
  Browser → FastAPI → PostgreSQL (learners, attempts, events, pass_transactions)
          ← current attempt + latest 20 session events ←
```

**Why keep them separate?** The historical files describe external learners. Local profiles represent actions we deliberately perform. Combining them would change denominators, mix ID namespaces and make the simulated behavior look like historical evidence. Completing a practice session today changes the local inspector only.

<a id="phase-0"></a>
## Phase 0 · Product and dataset discovery

**Question.** Which records tell us what a learner tried, what they finally submitted and what resources they used?

**New features** — A reproducible download process, a small inspection sample and a full set of verified archives for local analysis.

**EdNet-compatible tracking** — We inspected existing KT4 rows to identify the seven fields and the meaning of each item prefix. We checked that a question response references a question, while listening playback references a bundle. This phase produced no learner events.

### 0.1 · Inspect the source before designing the app

1. **Locate the data.** We used the [official EdNet repository](https://github.com/riiid/ednet) and its download links. The archive is organized by learner. The filename supplies the historical learner ID, so a CSV row alone cannot identify its owner.
2. **Start with a small slice.** [sample.sh](../scripts/sample.sh) requested the first 16 MiB of KT4 plus Contents. The original exploration decoded complete ZIP entries and checked their lengths and checksums. We excluded the incomplete last entry. That yielded 4,627 learners and 1,927,364 events. The archive prefix was a convenience sample, so we used it to check parsing and dashboard design.
3. **Scale to the complete release.** [download.sh](../scripts/download.sh) uses curl with retries and resume support, then runs `unzip -tq` on each ZIP. KT1–KT4 and Contents passed integrity checks. About 3.5 GB stayed under the ignored `data/` directory. ZIP integrity establishes that the archives decompress correctly. Semantic checks happen separately.
4. **Inspect actual headers.** KT1 uses `timestamp, solving_id, question_id, user_answer, elapsed_time`. KT4 has the seven fields described [below](#schema-v2). The downloaded payments header uses `type` and the spelling `duaration`. Reading the real headers prevented a lookup against a nonexistent `payment_type` column.
5. **Replace the prototype with the full build.** The current builder expects complete ZIPs. The partial download remains useful for inspection. The original partial-ZIP parser is no longer part of the production build.

### 0.2 · Decide what each source contributes

| Source | Unit of observation | Decision and reason |
| --- | --- | --- |
| KT1 | One recorded question response | Compare accuracy and elapsed time by question part. A solving ID groups bundle work and cannot stand in for a browsing session |
| KT2 | Practice interaction | Useful for understanding entry, selection and submission. Excluded from combined counts because these actions overlap with KT4 |
| KT3 | Practice and resource interaction | Adds explanation and lecture visits. Kept separate for the same overlap reason |
| KT4 | One action at a recorded time | Main source for sequences, answer changes, engagement, multimedia and commerce |
| Contents | Metadata for an item | Map questions to bundles, answer keys and parts, lectures to duration and payment items to type. Coupon metadata is available but the dashboard counts enrollment events directly |

### 0.3 · Translate evidence into product decisions

- A learner can select A and then C. We need a history of both actions and a separate final answer for scoring.
- Questions share a bundle. We enter and submit the bundle once, while recording responses against individual questions.
- The same action name can refer to different resources. For example, `enter b1` starts practice and `enter e1` opens an explanation. Counting every `enter` as practice would inflate the funnel.
- Every one of the 16,488,061 logged KT4 bundle entries matched a submission in our reconstruction. We therefore show repeat-practice milestones and potential friction. These records cannot establish the true rate of abandonment.
- The original app uses its own English passage, questions and explanations. Local IDs such as `q1` belong to the local content set. Historical Contents must never supply the answer key for a local question with the same ID.

<a id="phase-1a"></a>
## Phase 1A · Learner identity, sessions and event capture

**Goal.** Make a profile choice persist across refreshes and let the learner inspect what the server recorded. Initial implementation: `f357a94`.

**New features** — Four fictional learner profiles, custom nicknames, session switching, diagnostic and sprint selection, and an expandable event inspector.

**EdNet-compatible tracking** — `session_start` and `mode_selected` are local extensions. A session start leaves `source` empty. A mode selection carries `diagnosis` or `sprint`. Both leave `item_id`, `user_answer`, `cursor_time` and `attempt_id` empty. Count a practice start only once the learner enters a bundle.

### Build and run order

Phase 1A is the first working slice. It does not include answering questions. It only proves that a learner can open the app, choose a profile, start a session, pick a mode and inspect the saved events.

Writing `app.py` alone is not enough. Phase 1A needed these files together:

| File | Role in 1A | 1A part in today's file |
| --- | --- | --- |
| [schema.sql](../learner/schema.sql) | Create `learners` and `events` | Lines 1–24: `learners`, `events`, and the session index. Lines 26–45 later upgrade that original `events` table to schema v2. Lines 47 onward are later phases |
| [app.py](../learner/app.py) | FastAPI backend for profiles, sessions and events | Lines 1–91: startup, `/`, `/profiles`, `/events`, and `recent()`. A few imports and extra `recent()` columns were added later. Lines 93 onward are later phases |
| [index.html](../learner/index.html) | Home page the learner sees | Home markup on lines 73–79, 101–104 and 150–152. Page logic on lines 154–166, 281–298, 311–319 and 441–452 plus 460. Other lines are later phases or later additions inside `openSession()` and `activity()` |
| [run.sh](../learner/run.sh) | Start Uvicorn so the browser can open the app | The whole file, lines 1–4 |
| [check.py](../learner/check.py) | Test that sessions and retries work | Lines 1–37: temporary schema, two learners, session start, mode selection, retries and cross-user rejection. Lines 23–27 also check the later schema-v2 event shape. Lines 38 onward are later phases |

The setup and run order is:

1. Create the empty database once with `createdb -h /tmp pace_learner_lab`.
2. Write `schema.sql`, `app.py` and `index.html`.
3. Start the app with `sh learner/run.sh`.
4. FastAPI applies `schema.sql` and seeds Maya, Alex, Noah and Sofia if they are missing.
5. Open [Pace English](http://127.0.0.1:8765/) and test the 1A flow.

Today's `app.py` is larger than 1A. Later phases added practice, explanations, media, elimination, commerce and export to the same file. 1A is only the identity, session and mode-selection part.

| Step | How it works | Why it matters |
| --- | --- | --- |
| 1. Start the app | [run.sh](../learner/run.sh) launches Uvicorn on `127.0.0.1:8765`. FastAPI's `lifespan()` applies [schema.sql](../learner/schema.sql) and seeds four stable UUIDs with conflict handling | Restarting the app keeps the existing profiles and data |
| 2. Choose a learner | `GET /profiles` returns Maya, Alex, Noah, Sofia and any custom profiles. `POST /profiles` validates a nickname and assigns a UUID | A display name can change or repeat. Event ownership depends on the ID |
| 3. Restore context | [index.html](../learner/index.html) stores the last learner in local storage and the active learner, session and attempt in tab session storage | Refresh can reuse the same session. Explicitly switching learners or selecting New session creates a fresh session |
| 4. Record a session | `openSession()` posts to `/events`. For a start, the event ID equals the session ID. The API checks the learner exists and verifies session ownership | Repeating the start request on reload produces one stored start |
| 5. Choose a mode | A new event ID records `mode_selected` with source `diagnosis` or `sprint` | We can distinguish selecting a mode from entering a practice attempt |
| 6. Inspect the write | `recent()` returns the latest 20 events by descending database sequence. `activity()` renders the time, action, item and expandable JSON | A learner can trace a click to a stored row. Older events remain in PostgreSQL |

**Concurrency and retries.** [app.py](../learner/app.py) uses a transaction-level advisory lock keyed by session to serialize writes for that session. A unique event ID prevents duplicate inserts. A repeated ID with conflicting content is rejected. This is idempotency: retrying the same request leaves the saved result unchanged.

**Evidence.** The rollback test created two learners, switched sessions, repeated requests and checked that one learner could not reuse the other's session. A later browser test confirmed that refresh retained the selected answer and current question. These checks validate local profile separation. A user-supplied UUID does not authenticate a real person.

<a id="schema-v2"></a>
## Event schema v2 · Align the local contract with KT4

**Decision.** The first implementation used `event_type` and `occurred_at_utc`. We adopted the original KT4 field names to reduce translation work and make local rows easier to compare with the historical CSVs. Commit `6b18984`.

**New features** — A versioned event table, a migration that compares old and new rows, and an inspector that shows the seven KT4 fields first.

**EdNet-compatible tracking** — The API returns one row per action. The table below describes the contract as used through Phase 1G. Empty fields are SQL `NULL` and appear as JSON `null`. A zero media position means the start of a clip.

| KT4 field | Local representation | Example or rule |
| --- | --- | --- |
| `timestamp` | PostgreSQL bigint | Unix milliseconds derived from server transaction time. Client click time and network delay are not measured separately |
| `action_type` | Text with database checks | `enter`, `respond`, `erase_choice`, `undo_erase_choice`, `submit`, `quit`, `play_video`, `pause_video`, `play_audio`, `pause_audio`, `pay`, `refund`, `enroll_coupon` and the local actions `session_start` and `mode_selected` |
| `item_id` | Nullable text | Bundle `b1` or `b2`, question `q1`–`q6`, explanation `e1`–`e6` or lecture `l1`–`l2`. Commercial actions use `p89`, `p17` or `c29`. Null for session and mode events |
| `cursor_time` | Nullable nonnegative bigint | Playback position in milliseconds on play and pause events only. Current clips accept 0–21,000 inclusive |
| `source` | Nullable text | `diagnosis`, `sprint`, `review` or `archive`. Null on session start and commercial events |
| `user_answer` | Nullable text | Lowercase `a`–`d` for the selected, eliminated or restored choice. Null otherwise |
| `platform` | Text | The browser writes `web` except on commercial events, where it is null |

The API selects those seven fields first. We retain **event_id** for deduplication, **user_id** for ownership, **session_id** for the visit and **attempt_id** for one run through a bundle. **seq** orders stored events, **received_at_utc** retains database timestamp precision, **origin** marks local manual activity and **schema_version** identifies the contract. The attempt table holds retry relationships separately.

**Migration procedure.** [migrate_v1.sql](../learner/migrate_v1.sql) locked the event table and copied the expected transformed values into a temporary table. It applied the schema twice, compared row counts and checked for missing or changed values before committing. All 10 existing events passed the comparison. The millisecond conversion floors fractional milliseconds. This one-time script expects the old column names. Current installations use the normal startup schema.

<a id="local-db"></a>
## Local app database · Build and store Pace English records

**Goal.** Give the local practice app a PostgreSQL database that can save reliable events and the current app state. The event rows use EdNet-like KT4 names. The database is not a copy of the historical EdNet files.

**Decision.** Compatible with EdNet means the saved actions can be compared with KT4 and later exported in a KT-style shape. It does not mean loading `KT1.zip`–`KT4.zip` into PostgreSQL, and it does not mean using only the historical CSV layout. Historical archives stay in `data/`. Local profiles, attempts and events stay in `pace_learner_lab`.

**Why the first slice already needs this database.** Phase 1A only lets a learner choose a profile, start a session and pick a mode. Those actions still need a server-side record. The browser can draw the page, but PostgreSQL is the official store for who acted, which session is open and which events were saved.

### What the database stores

The event log answers “what happened?” The other tables answer “what is true right now?” A learner can choose A and then C. Both `respond` rows stay in `events`. `attempts.answers` keeps only the latest choice used for scoring.

| Table | What one row stores | Why the app needs it |
| --- | --- | --- |
| `learners` | One local profile: UUID, display name and persona label | Event ownership depends on the ID. Names can repeat |
| `events` | One saved action, with the seven KT4 fields plus local tracking columns | This is the EdNet-like history |
| `attempts` | One run through a bundle: answers, score, retry link, open explanation and eliminated choices | Refresh, scoring and retry need current state, not only the event list |
| `pass_transactions` | One simulated purchase, refund or coupon | Premium access and refunds need a ledger tied to the matching event |

The `events` table keeps the KT4 names first: `timestamp`, `action_type`, `item_id`, `cursor_time`, `source`, `user_answer` and `platform`. It also keeps local columns that historical CSVs do not have: `event_id`, `user_id`, `session_id`, `attempt_id`, `received_at_utc`, `origin`, `schema_version` and `seq`. `session_start` and `mode_selected` are local actions. They are stored here and left out of a KT4 export.

### How the database is built

1. **Create the empty database once.** From the repository root, run `createdb -h /tmp pace_learner_lab`. This creates the named PostgreSQL database. It does not create the tables yet.
2. **Start the app.** [run.sh](../learner/run.sh) launches Uvicorn. FastAPI's `lifespan()` in [app.py](../learner/app.py) connects to `host=/tmp dbname=pace_learner_lab`.
3. **Apply the schema.** Startup runs [schema.sql](../learner/schema.sql). The file creates missing tables and then applies later upgrades in order: schema v2 names, practice attempts, explanations and retries, media constraints, eliminated choices, and simulated commerce.
4. **Seed the demo learners.** Startup inserts Maya, Alex, Noah and Sofia with fixed UUIDs. `ON CONFLICT DO NOTHING` leaves existing profiles and saved rows unchanged.
5. **Upgrade an old v1 database only if needed.** [migrate_v1.sql](../learner/migrate_v1.sql) is the one-time verified rename from `event_type` and `occurred_at_utc` to the KT4 names. Current installations use the normal startup schema.

Restarting the app reapplies `schema.sql`. Because the statements use `IF NOT EXISTS` and guarded upgrades, a restart keeps existing profiles, attempts and events.

### Design order and startup order

The schema is designed before the feature is used. FastAPI does not invent the tables. `schema.sql` already defines them. Startup only applies that file.

This is different from creating every table by hand before writing any backend code. The design still comes first. The running app then applies the current schema when it boots.

`lifespan()` in [app.py](../learner/app.py) does two separate jobs:

1. Run `schema.sql` to create or upgrade tables.
2. Seed the four demo learners if they are missing.

The seed is only those starter profiles. It is not the database build. `createdb` creates the empty database. `schema.sql` creates the tables. FastAPI runs those table commands and the seed when the server starts.

### How the database grew with each feature

This is one local database, `pace_learner_lab`. It stayed small because Pace English is a local practice lab. Later phases added tables, columns and checks to the same database. They did not create a separate database for each phase.

The `events` table is the continuous record. New features add action types and supporting tables. Earlier event rows stay in place. Each phase saved real local rows so that feature could be tested.

| Phase | What the database gained | What a saved row made testable |
| --- | --- | --- |
| 1A | `learners` and `events` | Choose a profile, start a session, select a mode |
| Schema v2 | KT4-style event column names | Compare a local event with a historical KT4 row |
| 1B | `attempts` | Save answers, refresh, submit once and keep a score |
| 1C | Retry and explanation fields | Reopen explanations and start a linked retry |
| 1D | Media action checks | Store lecture and listening play or pause positions |
| 1E | `attempts.eliminated` | Cross out and restore choices without changing the scored answer |
| 1F | `pass_transactions` | Simulate a pass, refund or coupon and keep the matching event |

### What this database does not do

- It does not import historical EdNet learners or events.
- It does not feed the historical dashboard.
- It does not store Santa's original questions, videos or payment prices.
- A local ID such as `q1` belongs to Pace English. Historical Contents must not supply the answer key for that local question.

**Evidence.** [learner/check.py](../learner/check.py) applies `schema.sql` in a rollback-only test schema and checks session ownership, retries, scoring, media, elimination and commerce. The README startup path remains `createdb` once, then `sh learner/run.sh`.

<a id="phase-1b"></a>
## Phase 1B · Multi-question practice and reliable scoring

**Goal.** Let a learner move among three questions, change answers and submit one attempt. We chose a shared reading passage to exercise the relationship between a bundle and multiple questions. Commit `b75c7a9`.

**New features** — A three-question reading bundle with numbered navigation, saved answers, revision history, refresh recovery and one final score.

**EdNet-compatible tracking** — `enter` opens `b1`. Each changed choice writes `respond` with `q1`–`q3` and a lowercase `user_answer`. `submit` closes `b1`. The attempt ID stays constant. Navigation and refresh do not create extra responses.

### From a click to a score

1. **Open the bundle.** After mode selection, the browser creates an attempt UUID and sends `POST /practice` with `enter` and `b1`. The server requires a mode for this learner and session. It inserts an attempt with empty JSONB answers, an unset score and the chosen source.
2. **Render the questions.** The email is in the HTML. The server's `QUESTIONS` mapping contains prompts, four options per question and the answer keys. `practice_state()` sends only prompts and options until submission. This keeps the scoring key on the server while the learner is answering.
3. **Save each change.** `draw()` displays the current question. Choosing a different option calls `sendAction()` with `respond`, the question ID and the selected letter. The API validates the item and answer, updates that question in `attempts.answers` and writes an event in the same transaction. Selecting an already highlighted option in the UI generates no additional response.
4. **Navigate and recover.** Back, Next and the numbered buttons change the question index without recording a new response. The browser stores the index. After refresh, `GET /practice/{attempt_id}` checks the user and session and returns the saved state. Leaving practice removes the active attempt pointer. A new mode choice starts another attempt.
5. **Submit once.** The UI exposes Submit after all three choices exist. The API also verifies the exact set of question IDs, locks the attempt row and counts matches against the server key. It writes the score and bundle submission together. A repeated submit returns the saved result. A later response is rejected.
6. **Enforce the boundary.** The database enforces one bundle entry and one bundle submission per attempt. The session lock and row lock prevent a simultaneous answer change from racing the score calculation. The score constraint currently assumes a three-question bundle.

### Worked example · One incorrect final answer

The following local example mirrors the checked flow. Each row has its own event ID. All six rows share a learner, session, attempt and `sprint` source.

| Order | Action | Item | Answer | Effect on the attempt |
| ---: | --- | --- | --- | --- |
| 1 | enter | b1 | — | Create an empty attempt |
| 2 | respond | q1 | a | Store A for question 1 |
| 3 | respond | q1 | c | Replace A with C and retain both events |
| 4 | respond | q2 | b | Store B for question 2 |
| 5 | respond | q3 | a | Store A for question 3 |
| 6 | submit | b1 | — | Compare C, B, A with C, B, D and save 2/3 |

**What to count.** This is four selections, one revision, three graded questions, two correct answers and one submitted bundle. The `events` table answers “what happened in order?” The `attempts` table answers “what did the learner finally submit?” Counting response rows as completed questions would give the wrong denominator.

**Evidence.** The database test exercised repeated entry, a missing answer, an unknown question, a stale replay of the original A after C, duplicate submissions and a post-submit edit. The browser test changed A to C, refreshed on question 2 and finished with C, B, D. It displayed 3/3 and produced a single submission.

<a id="phase-1c"></a>
## Phase 1C · Results, explanation visits and linked retries

**Goal.** Make feedback actionable while preserving evidence of the first attempt. Commit `41a2261`.

**New features** — Per-question feedback, a Mistakes only filter, explanations and a full retry that preserves the first score.

**EdNet-compatible tracking** — Opening and closing an explanation writes `enter` and `quit` on its explanation ID with `source=review`. The visit belongs to the submitted attempt. A retry writes a fresh bundle `enter`, question responses and a `submit`, all with `source=review`. The local `retry_of` field links attempts. Filtering alone has no dedicated action.

1. **Reveal feedback after scoring.** Once `score` is set, `practice_state()` adds correctness, the correct letter and an explanation ID to each question. A score of zero still counts as submitted. The browser shows both answers for a mistake.
2. **Focus review.** `drawReview()` filters to incorrect questions when the learner selects Mistakes only. This is a display filter. It never edits the saved answers or reduces the size of a retry. A perfect result hides the filter.
3. **Record an explanation visit.** Opening the explanation for question 3 sends `enter e3` with the submitted attempt ID. The server stores `open_explanation` and returns the requested text. Closing it sends `quit e3`. The source is `review` even when the original attempt was a sprint.
4. **Keep the event sequence valid.** The server rejects explanations before submission and rejects closing the wrong explanation. The UI closes the current explanation before switching explanations, filtering, returning home or retrying. The unique index applies only to bundle entries and submissions, allowing repeated explanation visits. Abruptly closing a tab can leave a missing quit event.
5. **Retry without overwriting.** Retry all 3 questions sends a new attempt ID with `retry_of` pointing to the submitted parent. The server checks ownership, session, bundle, submission and closed explanation state. The new attempt begins with blank answers and source `review`. Its responses and final score belong to that new ID.

**Evidence.** The browser test intentionally scored 2/3, filtered to question 3, opened the explanation about arriving at 9:15 and retried for 3/3. The database test checked two visits to the same explanation, rejected invalid transitions and confirmed the parent's score remained 2/3. Both test environments rolled back their writes. The live schema upgrade separately compared and preserved 24 existing events and two attempts. These counts describe the migration checkpoint.

**Interpretation.** A higher retry score demonstrates that the learner changed the submitted answers. Repeating the same questions after seeing feedback cannot establish a lasting learning gain.

<a id="phase-1d"></a>
## Phase 1D · Video lectures, listening practice and multimedia tracking

**Goal.** Let learners study a listening skill, apply it to a spoken announcement and inspect how the player records their actions. Commit `99d82b7`.

### New features

| Resource | What the learner can do | Why we included it |
| --- | --- | --- |
| [Spot a schedule change](../learner/media/l1.mp4) · `l1` | Watch a meeting move from 10:00 to 11:00 and read the transcript | Learn to recognize a correction signaled by “but” |
| [A quarter of an hour](../learner/media/l2.mp4) · `l2` | Work backward from an 8:30 departure to an 8:15 arrival | Practice converting a time expression into a concrete arrival time |
| [Hotel announcement](../learner/media/b2.wav) · `b2` | Replay one announcement while answering three questions, review mistakes and retry | Apply both clues to a new situation. The third question checks a separate detail |

### EdNet-compatible tracking

The table uses the actual IDs and source values sent to PostgreSQL. A dash means the field is null. All rows belong to the current learner and session.

| Learner action | `action_type` | `item_id` | `source` | `cursor_time` | Attempt |
| --- | --- | --- | --- | --- | --- |
| Open a lecture | `enter` | `l1` or `l2` | `archive` | — | — |
| Start or resume video | `play_video` | Lecture ID | `archive` | Current position in ms | — |
| Pause or reach the video end | `pause_video` | Lecture ID | `archive` | Current position in ms | — |
| Leave via the app | `quit` | Lecture ID | `archive` | — | — |
| Start listening practice | `enter` | `b2` | `sprint` or `review` | — | New |
| Play or resume the announcement | `play_audio` | `b2` | Attempt source | Current position in ms | Current |
| Pause or reach the audio end | `pause_audio` | `b2` | Attempt source | Current position in ms | Current |
| Select or revise an answer | `respond` | `q4`, `q5` or `q6` | Attempt source | — | Current |
| Submit all three answers | `submit` | `b2` | Attempt source | — | Current |

In this playback example, only `respond` carries a `user_answer`. Listening explanations use `e4`–`e6` and follow the Phase 1C review rules. Playback of the same announcement during a retry belongs to the new attempt.

### How we built it

1. **Prepare the media.** We wrote the English examples, generated speech with Sound and split the recording into three 21-second clips. We rendered illustrated text slides with Pillow and encoded the two narrated MP4s with FFmpeg. The announcement is a separate WAV. We checked the durations with ffprobe and reviewed the final audio and lesson frames. The repository contains the finished assets. The one-off production scripts are outside the repository.
2. **Serve known items.** The `MEDIA` mapping in [app.py](../learner/app.py) pairs each ID with a filename and measured duration. `GET /media/{item_id}` serves only those files. HTTP byte ranges let the browser seek. Fetching the file alone does not count as playing it.
3. **Reuse practice logic.** The `BUNDLES` mapping separates reading `b1` from listening `b2`. The server selects the question set from the stored attempt and rejects items from another bundle. The listening panel keeps one audio element across all three questions. A retry starts the same bundle with blank answers and resets the recording.
4. **Capture actual player transitions.** In [index.html](../learner/index.html), `watch()` listens for browser `playing`, `pause` and `ended` events. A flag suppresses repeated notifications of the same state. The handler rounds `currentTime × 1000` to an integer. A seek changes the position observed at the next play or pause. It creates no separate seek event.
5. **Preserve write order.** `track()` captures IDs before scheduling the request and queues writes in order. Closing a playing lecture pauses it and waits for pending playback writes before sending `quit`. Submitting a listening exercise similarly stops the audio first. The inspector shows seconds for readability and raw milliseconds in expanded JSON.
6. **Validate before saving.** `POST /playback` checks event identity, media type, session ownership and cursor bounds. Video play, pause and quit require an open lecture. Audio requires an unsubmitted `b2` attempt owned by the same learner and session. The [database constraints](../learner/schema.sql) restrict action and item combinations and require positions only on playback actions. Server-side duration checks reject values above the clip length.
7. **Preserve existing records.** The migration compared snapshots before and after the schema change. All 24 existing events and two attempts were preserved. Those counts describe the migration checkpoint. New media interactions continue to use schema version 2.

### Worked example · A seek followed by a retry

The real-time Chrome check produced the following sequence. Positions can vary slightly with browser timing.

| Step | Recorded evidence | What it demonstrates |
| --- | --- | --- |
| Open lesson 1, play, seek and leave | `enter l1 → play_video 0 → pause_video 6114 → quit l1` | The player captured the new cursor before exiting |
| Repeat with lesson 2 | `enter l2 → play_video 0 → pause_video 6119 → quit l2` | The second visit used its own lecture ID |
| Start the exercise and seek | `mode_selected → enter b2 → play_audio 0 → pause_audio 4010` | The audio position belongs to the listening attempt |
| Answer and submit | `respond q4=d → respond q5=b → respond q6=a → submit b2` | The revised departure is 2:30, the meeting time is 2:15 and guests need their room key. The score was 3/3 |
| Retry | `enter b2` on a fresh attempt with `source=review` | The retry retained listening content and left the original submission intact |

**Evidence.** The first browser check timed out during seeking under a virtual clock. The real-time run passed. [The rollback checks](../learner/check.py) accepted a 21,000 ms pause, rejected 21,001 ms, verified duplicate event handling, and rejected wrong media types, wrong learner IDs, cross-bundle answers and audio after submission. The live server returned HTTP 206 and the requested 128 bytes for each asset.

**Limits.** The 6,114 ms cursor is where the player stopped. The test deliberately skipped ahead, so it cannot stand for 6,114 ms of viewing. Closing the tab abruptly can omit a pause or quit. The app does not separately track opening a transcript, seeking, or reaching the end. A pause at the end alone cannot prove attention or comprehension.

<a id="phase-1e"></a>
## Phase 1E · Answer elimination and restoration

**Goal.** Let a learner rule out a distractor without accidentally selecting it. Keep enough history to distinguish a strategy for solving a question from a revision of the answer. Commit `18c539a`.

### New features

- **Eliminate** crosses out an unselected choice. **Restore** makes it selectable again without selecting it. To eliminate the current answer, first choose a different one.
- Marks survive question navigation and a tab refresh. A retry starts with empty answers and no marks. Reading, listening and review use the same controls.
- A learner can eliminate several choices. Eliminating every option before answering leaves the question unanswered. Restore one to continue. The app never selects the remaining option automatically.

### EdNet-compatible tracking

A real KT4 sequence for `q3836` contained `erase_choice`, `undo_erase_choice` and then `respond`, each with the letter `a`. This confirmed that the action determines what the letter means. The following example uses local reading question `q1`.

| Learner action | `action_type` | `item_id` | `user_answer` | Answer used for grading |
| --- | --- | --- | --- | --- |
| Choose A | `respond` | `q1` | `a` | A |
| Change to C | `respond` | `q1` | `c` | C |
| Cross out A | `erase_choice` | `q1` | `a` | C |
| Restore A | `undo_erase_choice` | `q1` | `a` | C |

All four rows share the learner, session, attempt and study source. Each has its own event ID and a null cursor. There is one answer revision, one elimination and one restoration. Taking the last nonempty `user_answer` would incorrectly grade A. Filter to `respond` first.

### How we built it

1. **Separate the controls.** In [index.html](../learner/index.html), `draw()` renders an answer button and a labeled toggle for each letter. It disables the answer button for crossed-out choices and disables elimination for the selected letter. The control label and strikethrough convey the state without relying on color.
2. **Save independent state.** [schema.sql](../learner/schema.sql) added `attempts.eliminated` as a JSONB object defaulting to `{}`. For example, `{"q1":["a","b"]}` leaves the same letters available on question 2. The existing `attempts.answers` remains the scoring input.
3. **Validate the action.** The [practice handler](../learner/app.py) verifies ownership, bundle membership, choice and submission state. It rejects eliminating a selected letter, restoring an available letter, selecting an eliminated choice and editing a submitted attempt.
4. **Write the event and state together.** Under the attempt row lock, the server adds or removes the letter, stores sorted marks, and removes an empty question entry. It writes the KT4 action in the same transaction. A replay with the same event ID returns the current state without applying the edit twice.
5. **Restore the correct context.** Resuming an attempt loads its marks from PostgreSQL. A retry creates a new attempt linked to the original, with `source=review`. The earlier attempt retains its own marks and score.

**Evidence.** [Rollback tests](../learner/check.py) covered both bundles, multiple marks, invalid transitions, stale request replay, cross-bundle rejection, exact event order, scoring and clean retries. Chrome selected C, eliminated A, navigated away, refreshed and restored A. C stayed selected. The listening test restored A and then selected it. The migration preserved 24 existing events and two attempts.

**Reproduce it.** Follow the four rows above in Practice sprint, then expand Session activity. Read from oldest to newest. Confirm the last two letters are A while the highlighted answer remains C. Submit, retry and check that no marks carry over.

**Limit.** An elimination event records a learner action. It does not tell us why the learner rejected an option or whether elimination improved accuracy.

<a id="phase-1f"></a>
## Phase 1F · Simulated subscriptions, purchases, refunds and coupons

**Goal.** Generate realistic commercial event sequences without collecting financial information. Use the same learner across sessions so a purchase changes what the learner can access. Commit `24b53e6`.

### New features

- **Free and Premium.** Reading, listening, videos and feedback stay free. Premium unlocks up to ten recent submitted scores across sessions. Noah has permanent preview access without a fabricated payment. Use a free learner for simulations.
- **Fixed-term passes.** Choose a 30-day or 90-day pass. Only one paid pass can be active. The app calculates access when membership is read. It never bills or renews automatically.
- **Coupons.** A free learner can redeem `PACE7` once for seven days. Buying during the trial adds the pass duration to the coupon end date. A refund removes only the paid extension.
- **Two views.** Pass activity shows the learner’s ledger across sessions. Session activity shows the latest 20 events of the current visit, including successful commercial transitions.

### EdNet-compatible tracking

We checked actual KT4 payment, refund and enrollment rows and matched IDs to durations in Contents. The local coupon code and entitlement rules are simulation choices.

| Action | `action_type` | `item_id` | Local effect |
| --- | --- | --- | --- |
| Buy 30 days | `pay` | `p89` | Grant 30 days of Premium |
| Buy 90 days | `pay` | `p17` | Grant 90 days of Premium |
| Reverse an active purchase | `refund` | Same pass ID as purchase | Link to a specific purchase via the local ledger’s `refund_of` |
| Redeem PACE7 | `enroll_coupon` | `c29` | Grant seven days once per learner |

All four cases leave `source`, `platform`, `user_answer`, `cursor_time` and `attempt_id` empty. Local rows retain their event, learner and session IDs. A coupon code is validated in the request. The event stores only the coupon item ID. Rejected actions do not contribute to conversion or refund counts.

### How we built it

1. **Read the learner’s state.** [The membership API](../learner/app.py) checks the session owner, joins each transaction to its refund and compares expiry with the database clock. It returns score history only for a qualifying learner.
2. **Validate transitions.** The server locks the learner row before a write, preventing concurrent tabs from both buying an active pass. It checks the product ID, coupon eligibility or active purchase reference. Replaying the same event ID returns current state. Reusing it for different data is rejected.
3. **Keep records consistent.** [The schema](../learner/schema.sql) gives each ledger record the same UUID as its event. Both inserts share one transaction. A unique refund reference prevents two refunds of one purchase. A partial unique index prevents coupon reuse even after expiry.
4. **Show the result.** [The browser](../learner/index.html) refreshes access, expiry, score history and both activity views from the server response. Refreshing the page or switching profiles reloads the correct learner’s state.
5. **Preserve existing work.** The live migration compared and preserved 24 events, two attempts and four profiles. A read-only check confirmed there were no test transactions in the live ledger.

### Worked example · Buy, refund and keep a trial

| Step | Expected result | Expected commercial event |
| --- | --- | --- |
| Choose a free profile and submit a practice bundle | History stays locked | None |
| Buy 30 days, then refresh | Premium persists and shows the submitted score | One `pay p89` |
| Refund the 30-day purchase | Access returns to Free | `refund p89` |
| Try an invalid code, then redeem PACE7 | Only the valid code grants access | One `enroll_coupon c29` |
| Buy 90 days | Expiry extends 90 days beyond the trial | `pay p17` |
| Refund the 90-day purchase | Remaining trial access survives | `refund p17` |

**Evidence.** Chrome verified the five-event sequence, reload persistence, invalid code handling, Noah’s preview and a new free profile. [Rollback tests](../learner/check.py) also checked mismatched learners, repeated requests, second purchases, wrong refund references, coupon reuse, expiry, null KT4 fields and preservation of the original coupon end date.

**Interpretation.** This journey has two purchases, one distinct payer, two refunds and one coupon redemption. A refund does not erase the earlier purchase event. The explicit local refund link allows exact pairing. Historical KT4 can only support approximate pairing by learner, product and time. Neither source supplies actual revenue here.

<a id="phase-1g"></a>
## Phase 1G · Event inspection, data exports and synthetic learner journeys

**Goal.** Follow a learner action from its stored event to the exact row used for analysis. Explain why counts change when we move from clicks to submitted answers. Commit `5322fd5`.

### New features

- **Full history.** Open **Inspect history & export** from Pace English to see the selected profile across sessions. Filter the preview, page through 30 events at a time and select a row to inspect its JSON and CSV positions.
- **Three downloads.** Native, KT4 and KT1 use the same loaded snapshot. Filters and pagination change only the preview. Reload the snapshot to include activity recorded since the last load.
- **Reproducible journeys.** Choose a scenario, seed and UTC start date. These examples run in memory and leave PostgreSQL history, scores and memberships unchanged.

### EdNet-compatible tracking

The inspector reads existing events without adding a learner action for viewing or downloading them. Each file represents one learner and one origin. Keep the filename because it carries the origin and learner ID outside the KT headers. The KT4 field `source` describes the activity context, such as review.

| Download | Columns | Inclusion rule and analytical use |
| --- | --- | --- |
| Native | All seven KT4 fields plus `event_id`, `user_id`, `session_id`, `attempt_id`, `received_at_utc`, `origin`, `schema_version`, `seq`, `retry_of`, `refund_of` | Preserve every event, including flagged rows. Use the IDs to reconstruct sessions, retries and exact local refund links. |
| KT4 | `timestamp`, `action_type`, `item_id`, `cursor_time`, `source`, `user_answer`, `platform` | Keep mapped actions including revisions, eliminations, playback and purchases. Omit `session_start`, `mode_selected`, unmapped actions, repeated event IDs after the first and invalid media positions. |
| KT1 | `timestamp`, `solving_id`, `question_id`, `user_answer`, `elapsed_time` | Keep the last valid response to each question in a complete submission. Assign one solving ID per accepted submission in this snapshot. Use this file for final answers. |

**Timing limitation.** Each KT1 row shares the submission timestamp and the bundle's elapsed milliseconds from entry to submission. This includes idle time. Count duration once per learner and solving ID within the export. Summing all three rows would triple the time, and individual question times cannot be recovered.

### How we built it

1. **Read one history.** [The inspection endpoint](../learner/app.py) selects manual events by learner in database sequence order and joins attempt and transaction records for retry and refund links. Sequence order keeps events with identical timestamps distinguishable.
2. **Control the test inputs.** [The journey generator](../learner/journeys.py) derives UUIDs from the scenario, seed and start time. A seeded random generator advances a simulated clock. Repeating the inputs reproduces the same IDs, timestamps and CSV contents.
3. **Reconstruct attempts.** [The export code](../learner/exports.py) opens a draft on bundle entry and stores the latest response by question. On submit it checks the attempt, session, bundle, question set and timing. A retry gets a separate draft so it cannot overwrite the original answers.
4. **Expose data quality issues.** The mapper rejects mixed learners or origins. It flags missing session starts, backward timestamps, duplicates, invalid media positions and unsubmitted attempts. An open attempt may still be in progress. A missing submission alone cannot establish abandonment.
5. **Connect the preview to the files.** [The inspector](../learner/inspector.html) uses a lookup keyed by native sequence number to show one-based data row positions excluding headers. It downloads the CSV strings returned with the preview, so new activity cannot shift those positions mid-inspection.

### Worked example · Trace a revised answer

Run `sh learner/run.sh` if needed. Open the [event inspector](http://127.0.0.1:8765/inspector), select synthetic activity and choose **First visit and answer revision** with seed **42** and **2025-01-01** UTC. Download all three files.

| Event | Native row | KT4 row | KT1 row |
| --- | --- | --- | --- |
| Select A on q1 | 6 | 4 | Omitted because the learner changes the answer |
| Change q1 to C | 7 | 5 | 1, with `solving_id=1` |
| Submit b1 | 10 | 8 | Finalizes three rows with answers C, B and D |

**Interpretation.** Ten native events become eight KT4 actions after the two local actions drop out. Four response clicks produce three final answers. Counting response clicks as questions completed would overstate engagement.

### Other journeys to verify

| Scenario | What to look for |
| --- | --- |
| Leave before submission | The partial response stays in KT4. KT1 contains only the header. |
| Return seven days later | The same learner starts a second session exactly 604,800,000 milliseconds later. |
| Review a mistake and retry | Explanation entry and exit precede a fresh attempt linked by `retry_of`. |
| Interrupt a video and try listening | Compare lecture playback positions with audio events on the listening bundle. |
| Redeem a coupon, buy and refund | Trace `enroll_coupon`, `pay` and `refund` in KT4. Use native `refund_of` to identify the purchase. |
| Complete journey across two visits | With the same seed and date, expect 35 native events, 31 KT4 actions and 9 KT1 answers. |

<a id="phase-2"></a>
## Phase 2 · Historical analytics delivered ahead of the full platform

**Goal.** Answer product questions using observed behavior before building the entire learner app. We expanded a sample dashboard into a full KT4 report with three tabs and a separate KT1 benchmark. Commit `d0724aa` brought the scripts, template and tests into the organized repository.

**New features** — A standalone dashboard with behavior, learning and commercial tabs, device filters, daily activity inspection and monthly cohort heatmaps.

**EdNet-compatible tracking** — This report reads historical KT4 actions and a separate KT1 reference. Its metrics are derived from events. It writes no new learner events and does not query the local PostgreSQL app.

### 2.0 · Build the historical report

| Step | Technical task | Function and rationale |
| --- | --- | --- |
| 1. Build the reference | [benchmark.py](../analytics/benchmark.py) reads question metadata and streams KT1 learner files from the ZIP | Map question to part and key. Count responses, correct choices, unique learners per part and positive elapsed times. Save `data/benchmark.json` |
| 2. Prepare lookups | [build.py](../analytics/build.py) reads Contents into dictionaries | Join a response to its bundle and key, a lecture to its duration and a payment to its product type using IDs |
| 3. Partition the work | `build()` selects unique KT4 learner filenames. Four worker processes read batches of 400 files | Each learner's history stays together. This preserves ordering and avoids loading all 131 million rows into memory at once |
| 4. Reconstruct behavior | `summarize()` validates the seven-column header and sorts each learner's rows numerically by timestamp | Maintain open bundle drafts, distinct days, sessions, resource transitions, video positions and prior payments. Equal timestamps retain input order |
| 5. Aggregate by person | `process()` adds counters to device groups. A nonzero personal count also contributes one to the corresponding `u_` counter | A person who plays audio 20 times contributes 20 plays and one adopting learner |
| 6. Build reporting windows | `render()` fills missing dates with zeros, reconciles active-day totals, applies follow-up cutoffs and groups first-activity dates by month | Daily charts, retention and conversion use consistent definitions across device filters |
| 7. Render locally | The build writes `data/counts.json`, combines the aggregates with the benchmark and inserts the result into [template.html](../analytics/template.html) | The resulting `dashboard.html` opens offline. JavaScript switches tabs and filters using precomputed aggregates |

**Full-build scope.** The report covers 297,915 KT4 learners and 131,441,538 events. KT1 contributes a separate benchmark of 95,293,926 response rows from 784,309 files. The KT1 benchmark stays fixed when a KT4 device filter changes. All figures below use the All learners selection.

### 2A · User behavior and funnel analytics

**New features** — Daily activity, activation, repeat-practice milestones, engagement, friction indicators, device comparisons and retention cohorts.

**EdNet-compatible tracking** — Use every timestamped action for activity and return windows. Reconstruct bundle attempts from bundle `enter`, question `respond` and bundle `submit`. Infer historical sessions with a 30-minute gap because historical rows lack the local `session_id`.

**Question.** Do learners reach a meaningful practice milestone, repeat it and come back on later days?

| Measure | Implementation | Result and interpretation |
| --- | --- | --- |
| DAU | Count each learner once per shifted UTC date with any event. Drop the two boundary dates and include gaps as zero | 929,862 learner-days over 460 dates gives about **2,021 daily active learners**. Privacy shifts limit calendar interpretation |
| Activation | First matched submission containing at least one recognized answer within 24 hours of first activity, divided by all learners | 292,119 / 297,915 = **98.1%**. This measures observed practice, since signup time is unknown |
| Practice funnel | Count distinct learners who reached each milestone over their observed histories | 297,915 observed → 297,443 entered → 296,700 submitted with an answer → 286,454 reached two answered bundles → 265,245 reached five |
| Session frequency | Start a session at the first action or after a gap of at least 30 minutes | 1,404,224 sessions, about **4.7 per learner**. This historical rule differs from the explicit session ID in the app |
| Session span | Sum adjacent gaps shorter than 30 minutes and divide by sessions. Single-event sessions add zero time | A duration proxy. It includes short idle periods and cannot measure attention |
| Engagement | Group learners by distinct active dates and answered-bundle counts | 222,357 learners appear on one shifted date. This alone does not establish churn |
| Friction | Check entry-to-submit times and missing matched answers | 175,219 submissions under five seconds, 657,091 at least two minutes and 699,883 without a matched answer. Reading load, idle time and missing data can all affect these signals |
| Segmentation | Use each learner's set of nonblank platforms across the full history | 195,088 mobile only, 91,732 web only and 11,095 both. Device history includes future behavior relative to first activity |

#### How retention and conversion windows work

Let *t₀* be the first observed event for one learner. We report 1, 3, 7, 14, 30, 60 and 90 days.

- **Exact-day retention** counts someone once if any event occurs from *t₀ + N days* inclusive to *t₀ + (N + 1) days* exclusive. Returning on day 8 alone does not satisfy day 7.
- **Cumulative conversion** counts someone if their first observed payment occurs strictly before *t₀ + N days*. A payment exactly 24 hours after entry falls outside the one-day rate.
- **Follow-up eligibility** uses the first shifted date and the last shifted date in the whole dataset. A learner qualifies only if the first date plus the required span falls strictly before the last date. Day 7 retention needs eight days of coverage. Seven-day conversion needs seven. The global end date is an approximation because actual individual observation ends are unknown.
- **Cohorts** group by month of first shifted activity. Each heatmap cell uses its own eligible base. Hover over it to see counts. Reconcile a total by summing numerators and denominators separately before dividing.

| Window | Returned on that day / eligible | First observed pay within window / eligible |
| --- | --- | --- |
| 1 day | 28,576 / 297,915 = 9.6% | 16,450 / 297,915 = 5.5% |
| 7 days | 13,346 / 295,121 = 4.5% | 18,609 / 296,022 = 6.3% |
| 30 days | 5,179 / 281,189 = 1.8% | 19,818 / 281,665 = 7.0% |

The eligible population changes with the window. For a comparison of cumulative conversion over time for the same people, first restrict every window to one common mature cohort.

### 2B · Learning features and educational behavior

**New features** — Feature reach, study mode mix, learning paths, answer changes, video position and question-part comparisons.

**EdNet-compatible tracking** — Read resource `enter` events, `respond`, `erase_choice`, `undo_erase_choice`, `play_audio`, `pause_audio`, `play_video` and `pause_video`. The dashboard uses historical eliminations only. The app now produces the same action names in its separate local database.

**Question.** Which resources do learners use, in what order, and how do they revise answers?

1. **Measure reach separately from volume.** Divide unique users of a feature by the selected population. For example, 108,102 learners opened explanations 15,853,221 times. Report both numbers so frequent visitors do not dominate adoption. We cannot identify everyone who saw an offer to open an explanation.
2. **Recognize resource types.** For entry events, use the first character of the item ID to identify bundles, explanations and lectures. Tabulate practice starts by source. The historical source describes the study mode, while platform describes the device.
3. **Reconstruct two kinds of journeys.** Capture the first three recognized opens across each full history, including across sessions. Separately count consecutive opens within sessions and reset the previous resource after a 30-minute gap. The first view uses learners as its denominator. The second uses transitions.
4. **Calculate accuracy.** On bundle entry create a draft. Each recognized response updates that question's latest choice. On a matching submission remove the draft and grade only its final responses. This yielded 11,600,961 correct out of 17,887,883 graded answers, or **64.9%**. Unanswered or unmatched questions do not enter that denominator.
5. **Analyze revisions.** Compare consecutive different choices for a question in the same open attempt. Of 4,793,946 changes, 2,016,025 went from incorrect to correct and 1,255,259 went from correct to incorrect. The rest changed between incorrect options. An individual can revise one question several times.
6. **Estimate video progress.** For each learner–video pair, keep the maximum numeric play or pause cursor divided by a known positive duration. Ignore ratios above 105%. Of 338,978 eligible pairs, 256,048 reached at least 90%. A seek can reach that point without watching the preceding material.
7. **Compare question parts.** Show KT4 final-answer accuracy beside KT1 accuracy for each of seven parts. The KT1 long-response share counts elapsed times of at least 60,000 ms among positive durations. Questions in one bundle may share elapsed time, so summing them can overstate total study time.

### 2C · Commercial analytics

**New features** — Conversion windows, repeat buying, payment timing, approximate refund matching, product rankings and coupon comparisons.

**EdNet-compatible tracking** — Read historical `pay`, `refund` and `enroll_coupon` events by learner, time and item. The separate local simulator records these actions under its own learner IDs. No price is inferred from an item ID.

**Question.** How many learners pay, how often do they pay again and what can we establish about refunds?

| Measure | Count and calculation | Why the distinction matters |
| --- | --- | --- |
| Observed payer share | 23,789 learners with at least one pay event / 297,915 learners | Includes all observed history. Compare with the restricted 30-day conversion window above |
| Repeat purchase | 2,503 learners with at least two pay events / 23,789 payers | Uses payers as the base. The frequency view separates one, two and three or more payments |
| Time to first payment | Subtract first event time from first pay time and group at 1 hour, 1 day, 7 days and 30 days | First observed activity can itself be a payment. We do not know signup or trial start |
| Refund event ratio | 1,126 refunds / 26,583 payments = **4.2%** | Counts events. Separately, 1,096 payers had a refund. One person can generate several events |
| Refund timing | Keep the latest prior pay time for the same learner and item. Consume that match after a refund | 1,119 approximate matches, including 775 under seven days. Seven refunds had no match. Repeated purchases can overwrite earlier candidates |
| Coupon adoption | 603 enrollments from 582 learners. Of these learners, 69 also paid | A payment can precede enrollment. The comparison does not measure causal coupon lift |
| Product popularity | Rank the ten most purchased item IDs and show buyers, payments and refund events | Prices and transaction IDs are missing. Historical revenue, LTV and exact transaction-level refunds remain unavailable |

## Verification and reproduction

Run commands from the repository root. The [setup instructions](../README.md) list local prerequisites. A fresh clone excludes datasets, generated reports and the PostgreSQL database.

| Command or check | What it verifies | Evidence |
| --- | --- | --- |
| `python3 analytics/benchmark.py` then `python3 analytics/build.py` | Generate the KT1 benchmark and full report using local archives | Completed during dashboard development. The later cached render matched the existing HTML byte for byte |
| `python3 -B -m unittest discover -s tests` | [Three Python tests](../tests/test_metrics.py) cover final choices, duplicate submits, day boundaries, follow-up, transitions and refund matching | These three use local Contents and benchmark files. [Four export tests](../tests/test_exports.py) cover reproducibility, row mapping, full journeys and invalid sequences. All seven passed in Phase 1G |
| `node tests/test_dashboard.js` | [JavaScript checks](../tests/test_dashboard.js) use lightweight DOM substitutes to exercise three tabs across four filters, reconcile cohorts and check distribution totals | All four selections passed again during this update. This is a logic check, not a visual browser test |
| `.venv/bin/python -B -m learner.check` | [Database checks](../learner/check.py) create a temporary test schema, exercise the Python handlers and roll back | Passed through Phase 1G, including manual history reconciliation and synthetic isolation. Requires PostgreSQL and permission to create a schema |
| Headless Chrome with an isolated test server | Browser navigation, revised answer after refresh, mistake filtering, explanation view and successful retry, plus video seeking and listening playback | Phase 1G also passed source switching, pagination, row tracing and CSV download checks. The temporary browser harness is outside the repository |

### Inspect a local attempt yourself

1. Run `sh learner/run.sh` and open [Pace English](http://127.0.0.1:8765/). Use a fictional learner and choose Practice sprint.
2. Select A then C for question 1. Navigate to question 2 and refresh. Confirm that question 2 is still active and question 1 retains C.
3. Choose B for question 2 and A for question 3. Submit. Expect **2/3** and a single question under Mistakes only.
4. Open question 3's explanation. Retry all three questions with C, B, D. Expect **3/3** with a new attempt ID.
5. Expand Session activity. Read from the bottom upward because the newest event appears first. For the full history, run `psql -h /tmp -d pace_learner_lab` and use this read-only query. Replace the placeholder with the session UUID shown in the inspector.

```sql
SELECT e.seq, e."timestamp", e.action_type, e.item_id, e.cursor_time, e.user_answer,
       e.source, e.attempt_id, a.retry_of, a.score AS current_attempt_score
FROM events AS e
LEFT JOIN attempts AS a ON a.attempt_id = e.attempt_id
WHERE e.session_id = '<session UUID>'::uuid
ORDER BY e.seq;
```

The left join retains session and mode events, which have no attempt. The joined score is the attempt's current value. It repeats on earlier event rows because the query joins to the final stored state. Count submissions using the action type, and never sum the repeated scores.

### Inspect playback yourself

1. In [Pace English](http://127.0.0.1:8765/), choose **Spot a schedule change**. Play, pause, drag to a later time, resume and return to the library.
2. Expand **Session activity**. Find two `play_video` rows for `l1`. Compare their positions. Check that the in-app exit recorded `quit` with a null cursor.
3. Select **Listen to a hotel announcement**. Play, pause and resume it while answering the questions. Use the query above to check that the audio events and question responses share one attempt ID. The earlier lecture rows should have no attempt ID.
4. Retry after submitting. Compare the new attempt ID and `retry_of` with the original. The new audio events should use `source=review`.

## Repository and delivery history

| Commit | Change | Reason |
| --- | --- | --- |
| `f357a94` | Added learner selection, session capture and local database checks | Establish a testable interaction before implementing questions |
| `6b18984` | Migrated event names and time representation | Align the app with KT4 while preserving prior events |
| `be82892` | Established the project plan and progress record | Separate approved decisions from evidence of work completed |
| `d0724aa` | Organized analytics, scripts, tests, documentation and ignore rules | Keep reproducible source in Git and local data outside it |
| `b75c7a9` | Added three-question practice, resume and scoring | Support multiple responses without double-counting |
| `41a2261` | Added feedback, explanation visits and retries | Preserve first-attempt results while tracking review behavior |
| `99d82b7` | Added two narrated lessons, listening questions and playback tracking | Link media positions to the correct lecture or bundle and validate them against the clip duration |
| `18c539a` | Added choice elimination and restoration | Preserve the selected answer and record each change of strategy |
| `24b53e6` | Added simulated passes, linked refunds and coupons | Test access changes and commercial tracking without real billing |
| `5322fd5` | Added the inspector, three CSV formats and seven seeded journeys | Trace actions to answers and keep generated activity separate from manual history |

<a id="remaining-work"></a>
## Remaining work

These are planned milestones. No implementation or test result is claimed for them.

- **Phase 2 completion** requires documented metric contracts and a separate path from local events to source-labeled analytics. The current dashboard reads only historical data.
- **Phase 3** will investigate a product question and compare a predictive model with a baseline.
- **Phase 4** will add a read-only analyst assistant grounded in verified metrics.
- **Phase 5** will select an improvement from the evidence and evaluate it against a defined baseline and guardrails.

See [the plan](../EdTech_Product_Analytics_Project_Plan.md) for acceptance criteria and the approval sequence.
