# EdTech Product Analytics Lab · Engineering progress

This record covers the historical dashboard and Pace English through **Phase 1F** at commit `24b53e6`. The [project plan](../EdTech_Product_Analytics_Project_Plan.md) governs decisions and future scope. We add progress sections when the owner requests them. The [README](../README.md) covers installation.

## Where we are

We built the historical dashboard first to learn which actions we needed to capture in our own app. The numbered sections below follow the plan. The two systems still run independently.

| Checkpoint | What works | What remains |
| --- | --- | --- |
| [Phase 0](#phase-0) | Downloaded and checked five archives, inspected real events and selected sources | Complete the standalone event dictionary and remaining discovery notes |
| [Phase 1A](#phase-1a) | Switch learners, start sessions, select a mode and inspect saved events | Personas are fictional labels. There is no sign-in or entitlement enforcement |
| [Event schema v2](#schema-v2) | PostgreSQL and API responses use the seven KT4 names | Native actions and extra metadata still need an export policy |
| [Phase 1B](#phase-1b) | Answer three questions, revise choices, resume and submit once | Both modes use the same original bundle |
| [Phase 1C](#phase-1c) | Inspect answers, filter mistakes, open explanations and retry | Retry covers the full bundle. Review is scoped to the current result |
| [Phase 1D](#phase-1d) | Two narrated videos, a listening bundle, replay and playback positions | Seeking is visible indirectly. We cannot infer uninterrupted viewing |
| [Phase 1E](#phase-1e) | Eliminate and restore distractors in reading, listening and retries | Marks apply to one question within one attempt |
| [Phase 1F](#phase-1f) | Simulated subscriptions, refunds, coupon access and premium score history | No prices, real payments or automatic renewals |
| [Phase 2](#phase-2) | Three historical tabs, cohorts, device segmentation and a KT1 benchmark | Local app ingestion, source selection and formal metric documentation |
| [Later phases](#remaining-work) | Scope recorded in the plan | Phase 1G onward in the app, plus modeling, analyst tools and evaluation |

**How to read the tracking sections.** “EdNet-compatible” describes the KT4 column names and the matching actions we use. Phase 0 and Phase 2 read historical data. Phase 1 writes local events with `origin=local_manual`. The two local session actions are extensions. The matching names alone do not provide a working KT4 export or connect the app to the historical dashboard.

### How data moves

```text
Historical research
  KT4 + Contents → summarize each learner → counts.json ─────┐
  KT1 + Contents → benchmark by question part → benchmark.json ─┤
                                                            └→ dashboard.html
Local simulation
  Browser → FastAPI → PostgreSQL (learners, attempts, events)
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

**EdNet-compatible tracking** — The API returns one row per action. The table below describes the contract as used through Phase 1F. Empty fields are SQL `NULL` and appear as JSON `null`. A zero media position means the start of a clip.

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
| `python3 -B -m unittest discover -s tests` | [Three Python tests](../tests/test_metrics.py) cover final choices, duplicate submits, day boundaries, follow-up, transitions and refund matching | All three passed again during this documentation update. They use local Contents and benchmark files |
| `node tests/test_dashboard.js` | [JavaScript checks](../tests/test_dashboard.js) use lightweight DOM substitutes to exercise three tabs across four filters, reconcile cohorts and check distribution totals | All four selections passed again during this update. This is a logic check, not a visual browser test |
| `.venv/bin/python -B -m learner.check` | [Database checks](../learner/check.py) create a temporary test schema, exercise the Python handlers and roll back | Passed through Phase 1F, including membership and refund checks. Requires PostgreSQL and permission to create a schema |
| Headless Chrome with an isolated test server | Browser navigation, revised answer after refresh, mistake filtering, explanation view and successful retry, plus video seeking and listening playback | Passed during Phases 1B–1F. The temporary browser harness is outside the repository |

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

<a id="remaining-work"></a>
## Remaining work

These are planned milestones. No implementation or test result is claimed for them.

- **Phase 1G** covers exports and reproducible synthetic journeys.
- **Phase 2 completion** requires documented metric contracts and a separate path from local events to source-labeled analytics. The current dashboard reads only historical data.
- **Phase 3** will investigate a product question and compare a predictive model with a baseline.
- **Phase 4** will add a read-only analyst assistant grounded in verified metrics.
- **Phase 5** will select an improvement from the evidence and evaluate it against a defined baseline and guardrails.

See [the plan](../EdTech_Product_Analytics_Project_Plan.md) for acceptance criteria and the approval sequence.
