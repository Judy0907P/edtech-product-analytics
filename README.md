# EdTech Product Analytics Lab

How do learners move from a first practice attempt to repeat study and paid access? This portfolio project explores those questions from two angles. A historical dashboard analyzes EdNet activity, and **Pace English** lets you generate and inspect your own local events.

## Explore the historical dashboard

| View | What you can investigate |
| --- | --- |
| User behavior and funnel | Daily activity, activation, repeat practice, retention cohorts and device segments |
| Learning features | Resource journeys, answer revisions, multimedia use and accuracy by question part |
| Monetization | Time to payment, conversion cohorts, repeat purchases, coupons and refunds |

The dashboard uses 131,441,538 KT4 events from 297,915 learners. A separate KT1 benchmark covers 95,293,926 responses. The levels overlap, so their counts are never added together.

Run from the repository root with Python 3.13. The analytics scripts use the Python standard library. The optional download requires curl, unzip and about 3.5 GB of storage.

```sh
# Skip this step if you already have the archives.
sh scripts/download.sh

python3 analytics/benchmark.py
python3 analytics/build.py
```

Open the generated `dashboard.html` in a browser. To supply archives manually, put `KT1.zip`, `KT4.zip` and `contents.zip` in `data/`. The full download also includes KT2 and KT3. The partial download in `scripts/sample.sh` is for inspecting source files only.

Dates are privacy-shifted. Retention and conversion use first observed activity as a proxy for signup. Missing prices and transaction IDs limit commercial analysis. These observations cannot establish causal effects.

## Try Pace English

The learner app runs independently of EdNet. Switch fictional profiles, select diagnostic or sprint mode, then expand **Session activity** to inspect stored events. Both modes currently open the same original three-question reading bundle. Change a choice, navigate between questions and submit once all three have answers. Refreshing the tab restores the attempt. Leaving practice starts a fresh attempt on the next mode selection.

Each bundle records `enter`, one `respond` per selection or change, and a single `submit`. PostgreSQL keeps final selections separately for scoring. Session and mode events are local extensions.

After submission, select **Mistakes only** to focus on missed questions. Opening and closing an explanation records `enter` and `quit` against its explanation ID. Closing the browser may leave a visit without a quit event. **Retry all 3 questions** starts a blank attempt linked to the previous one. The original answers and score remain intact. Review events use `source=review`.

The current setup uses macOS, Python 3.13 and a running PostgreSQL server with a socket in `/tmp`. The local PostgreSQL role needs permission to create the database for initial setup.

```sh
python3 -m venv .venv
.venv/bin/pip install -r learner/requirements.lock
createdb -h /tmp pace_learner_lab  # once
sh learner/run.sh
```

Open [Pace English](http://127.0.0.1:8765/). The app uses local mock profiles without authentication. Use fictional names and keep it on localhost.

### Eliminate and restore choices

Select **Eliminate** beside an unselected reading or listening choice to cross it out. Use **Restore** before selecting that choice. Marks persist across navigation and refresh within the attempt. A retry starts with no marks. The selected answer is protected.

In **Session activity**, `erase_choice` and `undo_erase_choice` store the question ID in `item_id` and the affected letter in `user_answer`. Only `respond` updates the answer used for grading.

### Listening skills

Open either 21-second video lesson to study schedule changes or arrival times. Use the native controls to play, pause or seek. Each lesson has a transcript. Select **Try the listening exercise** or **Listen to a hotel announcement** from home. Replay the announcement as needed, answer three questions, then submit, review or retry.

The original spoken material was generated with Sound. The videos and exercise are served locally from `learner/media/`. Lecture visits use `l1` and `l2`. Audio belongs to the listening bundle `b2`. Expand **Session activity** for play and pause positions in milliseconds. Finishing playback records a pause. Seeking affects the next recorded cursor position. Abrupt tab closure can leave a missing pause or quit. Playback position alone cannot establish time spent watching.

### Simulate Premium access

Open **Free · Explore Premium** on the study home page with Maya, Alex, Sofia or a custom learner. Noah has permanent preview access. The simulation has no prices, payment details, real charges or automatic renewals. All exercises remain free.

1. Submit a practice bundle to create a score. Choose a 30-day or 90-day pass to unlock the last ten submitted scores across sessions.
2. Select **Simulate full refund** to reverse the active purchase. Free access returns unless an unexpired coupon remains.
3. On a free profile, redeem **PACE7** once for seven days. A subsequent pass adds time after the coupon period. Refresh the panel to recheck expiration.
4. Compare **Pass activity** across sessions with **Session activity** for the current session. Successful actions emit `pay`, `refund` or `enroll_coupon`. The product IDs are `p89` (30 days), `p17` (90 days) and `c29` (7 days). Commercial events leave study and device fields empty. Local refund records link back to the specific purchase.

## Check your setup

Run the analytics checks after generating the dashboard. The second command requires Node.js. The learner check uses a rollback-only PostgreSQL transaction.

```sh
python3 -B -m unittest discover -s tests
node tests/test_dashboard.js
.venv/bin/python -B -m learner.check
```

## Data and project notes

[EdNet](https://github.com/riiid/ednet) by Choi et al. is available under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). See the [research paper](https://arxiv.org/abs/1912.03072). This project computes local aggregates for noncommercial study. Archives, derived reports and local learner records stay outside Git.

- [Project plan and working agreement](EdTech_Product_Analytics_Project_Plan.md)
- [Progress and test evidence](docs/progress.md)

## Inspect and export Pace events

With Pace running, open the [event inspector](http://127.0.0.1:8765/inspector). Select a fictional learner to inspect their PostgreSQL history across sessions. Open a row to match its sequence number and event ID to the CSV row numbers. Filters and pagination affect the preview only. Downloads contain the full loaded snapshot.

For a repeatable demo, select synthetic activity, the full journey, seed 42 and January 1, 2025 UTC. Expect 35 native events, 31 KT4 actions and 9 KT1 answers. Compare with abandonment to see why an open attempt has responses but no KT1 answers. Synthetic journeys run in memory and leave profiles, scores and passes unchanged.

| CSV | What each row represents |
|---|---|
| Native | One recorded event with local identifiers, origin and available retry or refund links. Check the inspector for missing starts, duplicate IDs, open attempts and timestamps moving backward. |
| KT4 | One mapped action, including answer changes, media controls and simulated transactions. Session starts, mode selections, duplicate IDs after the first occurrence and invalid media positions are omitted. |
| KT1 | One final answer per question in a complete submission. The submission timestamp and solving ID are shared. Elapsed time is the entire bundle duration in milliseconds repeated on each row. Count it once per solving ID. |

Keep the filenames. They identify the learner and origin because the EdNet-style headers omit both. These files contain local examples and must stay separate from historical EdNet data.

Run `python3 -B -m unittest discover -s tests` for unit tests and `.venv/bin/python -B -m learner.check` for PostgreSQL checks in a temporary schema with rollback.
