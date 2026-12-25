# EdTech Product Analytics Lab · Engineering progress

This record covers the historical dashboard and Pace English through **Phase 1C** at commit `41a2261`. The [project plan](../EdTech_Product_Analytics_Project_Plan.md) governs decisions and future scope. We add progress sections when the owner requests them. The [README](../README.md) covers installation.

## Where we are

We built the historical dashboard first to learn which actions we needed to capture in our own app. The numbered sections below follow the plan. The two systems still run independently.

| Checkpoint | What works | What remains |
| --- | --- | --- |
| [Phase 0](#phase-0) | Downloaded and checked five archives, inspected real events and selected sources | Complete the standalone event dictionary and remaining discovery notes |
| [Phase 1A](#phase-1a) | Switch learners, start sessions, select a mode and inspect saved events | Personas are fictional labels. There is no sign-in or entitlement enforcement |
| [Event schema v2](#schema-v2) | PostgreSQL and API responses use the seven KT4 names | Native actions and extra metadata still need an export policy |
| [Phase 1B](#phase-1b) | Answer three questions, revise choices, resume and submit once | Both modes use the same original bundle |
| [Phase 1C](#phase-1c) | Inspect answers, filter mistakes, open explanations and retry | Retry covers the full bundle. Review is scoped to the current result |
| [Phase 2](#phase-2) | Three historical tabs, cohorts, device segmentation and a KT1 benchmark | Local app ingestion, source selection and formal metric documentation |
| [Later phases](#remaining-work) | Scope recorded in the plan | Phase 1D onward in the app, plus modeling, analyst tools and evaluation |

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

| KT4 field | Local representation | Example or rule |
| --- | --- | --- |
| `timestamp` | PostgreSQL bigint | Unix milliseconds derived from server transaction time. Client click time and network delay are not measured separately |
| `action_type` | Text with database checks | `enter`, `respond`, `submit`, `quit`, plus local `session_start` and `mode_selected` |
| `item_id` | Nullable text | Bundle `b1`, question `q1` or explanation `e1`. Null for session and mode events |
| `cursor_time` | Nullable nonnegative bigint | Reserved for media. Null in the implemented learner flows |
| `source` | Nullable text | `diagnosis`, `sprint` or `review`. Null on session start |
| `user_answer` | Nullable text | Lowercase `a`–`d` on responses. Null otherwise |
| `platform` | Text | The current browser app writes `web` |

The API selects those seven fields first. We retain **event_id** for deduplication, **user_id** for ownership, **session_id** for the visit and **attempt_id** for one run through a bundle. **seq** orders stored events, **received_at_utc** retains database timestamp precision, **origin** marks local manual activity and **schema_version** identifies the contract. The attempt table holds retry relationships separately.

**Migration procedure.** [migrate_v1.sql](../learner/migrate_v1.sql) locked the event table and copied the expected transformed values into a temporary table. It applied the schema twice, compared row counts and checked for missing or changed values before committing. All 10 existing events passed the comparison. The millisecond conversion floors fractional milliseconds. This one-time script expects the old column names. Current installations use the normal startup schema.

<a id="phase-1b"></a>
## Phase 1B · Multi-question practice and reliable scoring

**Goal.** Let a learner move among three questions, change answers and submit one attempt. We chose a shared reading passage to exercise the relationship between a bundle and multiple questions. Commit `b75c7a9`.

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

1. **Reveal feedback after scoring.** Once `score` is set, `practice_state()` adds correctness, the correct letter and an explanation ID to each question. A score of zero still counts as submitted. The browser shows both answers for a mistake.
2. **Focus review.** `drawReview()` filters to incorrect questions when the learner selects Mistakes only. This is a display filter. It never edits the saved answers or reduces the size of a retry. A perfect result hides the filter.
3. **Record an explanation visit.** Opening the explanation for question 3 sends `enter e3` with the submitted attempt ID. The server stores `open_explanation` and returns the requested text. Closing it sends `quit e3`. The source is `review` even when the original attempt was a sprint.
4. **Keep the event sequence valid.** The server rejects explanations before submission and rejects closing the wrong explanation. The UI closes the current explanation before switching explanations, filtering, returning home or retrying. The unique index applies only to bundle entries and submissions, allowing repeated explanation visits. Abruptly closing a tab can leave a missing quit event.
5. **Retry without overwriting.** Retry all 3 questions sends a new attempt ID with `retry_of` pointing to the submitted parent. The server checks ownership, session, bundle, submission and closed explanation state. The new attempt begins with blank answers and source `review`. Its responses and final score belong to that new ID.

**Evidence.** The browser test intentionally scored 2/3, filtered to question 3, opened the explanation about arriving at 9:15 and retried for 3/3. The database test checked two visits to the same explanation, rejected invalid transitions and confirmed the parent's score remained 2/3. Both test environments rolled back their writes. The live schema upgrade separately compared and preserved 24 existing events and two attempts. These counts describe the migration checkpoint.

**Interpretation.** A higher retry score demonstrates that the learner changed the submitted answers. Repeating the same questions after seeing feedback cannot establish a lasting learning gain.

<a id="phase-2"></a>
## Phase 2 · Historical analytics delivered ahead of the full platform

**Goal.** Answer product questions using observed behavior before building the entire learner app. We expanded a sample dashboard into a full KT4 report with three tabs and a separate KT1 benchmark. Commit `d0724aa` brought the scripts, template and tests into the organized repository.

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

**Question.** Which resources do learners use, in what order, and how do they revise answers?

1. **Measure reach separately from volume.** Divide unique users of a feature by the selected population. For example, 108,102 learners opened explanations 15,853,221 times. Report both numbers so frequent visitors do not dominate adoption. We cannot identify everyone who saw an offer to open an explanation.
2. **Recognize resource types.** For entry events, use the first character of the item ID to identify bundles, explanations and lectures. Tabulate practice starts by source. The historical source describes the study mode, while platform describes the device.
3. **Reconstruct two kinds of journeys.** Capture the first three recognized opens across each full history, including across sessions. Separately count consecutive opens within sessions and reset the previous resource after a 30-minute gap. The first view uses learners as its denominator. The second uses transitions.
4. **Calculate accuracy.** On bundle entry create a draft. Each recognized response updates that question's latest choice. On a matching submission remove the draft and grade only its final responses. This yielded 11,600,961 correct out of 17,887,883 graded answers, or **64.9%**. Unanswered or unmatched questions do not enter that denominator.
5. **Analyze revisions.** Compare consecutive different choices for a question in the same open attempt. Of 4,793,946 changes, 2,016,025 went from incorrect to correct and 1,255,259 went from correct to incorrect. The rest changed between incorrect options. An individual can revise one question several times.
6. **Estimate video progress.** For each learner–video pair, keep the maximum numeric play or pause cursor divided by a known positive duration. Ignore ratios above 105%. Of 338,978 eligible pairs, 256,048 reached at least 90%. A seek can reach that point without watching the preceding material.
7. **Compare question parts.** Show KT4 final-answer accuracy beside KT1 accuracy for each of seven parts. The KT1 long-response share counts elapsed times of at least 60,000 ms among positive durations. Questions in one bundle may share elapsed time, so summing them can overstate total study time.

### 2C · Commercial analytics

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
| `.venv/bin/python -B -m learner.check` | [Database checks](../learner/check.py) create a temporary test schema, exercise the Python handlers and roll back | Passed in Phase 1C. Requires PostgreSQL and permission to create a schema |
| Headless Chrome with an isolated test server | Browser navigation, revised answer after refresh, mistake filtering, explanation view and successful retry | Passed during Phases 1B and 1C. The temporary browser harness is outside the repository |

### Inspect a local attempt yourself

1. Run `sh learner/run.sh` and open [Pace English](http://127.0.0.1:8765/). Use a fictional learner and choose Practice sprint.
2. Select A then C for question 1. Navigate to question 2 and refresh. Confirm that question 2 is still active and question 1 retains C.
3. Choose B for question 2 and A for question 3. Submit. Expect **2/3** and a single question under Mistakes only.
4. Open question 3's explanation. Retry all three questions with C, B, D. Expect **3/3** with a new attempt ID.
5. Expand Session activity. Read from the bottom upward because the newest event appears first. For the full history, run `psql -h /tmp -d pace_learner_lab` and use this read-only query. Replace the placeholder with the session UUID shown in the inspector.

```sql
SELECT e.seq, e."timestamp", e.action_type, e.item_id, e.user_answer,
       e.source, e.attempt_id, a.retry_of, a.score AS current_attempt_score
FROM events AS e
LEFT JOIN attempts AS a ON a.attempt_id = e.attempt_id
WHERE e.session_id = '<session UUID>'::uuid
ORDER BY e.seq;
```

The left join retains session and mode events, which have no attempt. The joined score is the attempt's current value. It repeats on earlier event rows because the query joins to the final stored state. Count submissions using the action type, and never sum the repeated scores.

## Repository and delivery history

| Commit | Change | Reason |
| --- | --- | --- |
| `f357a94` | Added learner selection, session capture and local database checks | Establish a testable interaction before implementing questions |
| `6b18984` | Migrated event names and time representation | Align the app with KT4 while preserving prior events |
| `be82892` | Established the project plan and progress record | Separate approved decisions from evidence of work completed |
| `d0724aa` | Organized analytics, scripts, tests, documentation and ignore rules | Keep reproducible source in Git and local data outside it |
| `b75c7a9` | Added three-question practice, resume and scoring | Support multiple responses without double-counting |
| `41a2261` | Added feedback, explanation visits and retries | Preserve first-attempt results while tracking review behavior |

<a id="remaining-work"></a>
## Remaining work

These are planned milestones. No implementation or test result is claimed for them.

- **Phase 1D** is the next approval point. Capture lecture and listening playback actions with valid media positions. The historical dashboard already analyzes these signals, while the local player remains to be built.
- **Phases 1E–1G** cover choice elimination, simulated commerce, exports and reproducible synthetic journeys.
- **Phase 2 completion** requires documented metric contracts and a separate path from local events to source-labeled analytics. The current dashboard reads only historical data.
- **Phase 3** will investigate a product question and compare a predictive model with a baseline.
- **Phase 4** will add a read-only analyst assistant grounded in verified metrics.
- **Phase 5** will select an improvement from the evidence and evaluate it against a defined baseline and guardrails.

See [the plan](../EdTech_Product_Analytics_Project_Plan.md) for acceptance criteria and the approval sequence.
