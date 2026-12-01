# Fitness Coaching Analytics

[![CI](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml)
· **English** · [Português](README.pt-BR.md)

End-to-end analytics project for a (fictional) **online strength-training
coaching service**. A student signs up and sends an intake form; the coach
grants access for a period, prescribes training programs and answers
feedback; students follow the programs in an app and log every set. This
repository turns that raw app export into tested, documented tables that
answer business questions:

- Where do new students drop off before their first workout? (**onboarding funnel**)
- Are students training as planned? (**weekly adherence**)
- Are they getting stronger? (**load progression per exercise**)
- Who quits, why, and can we see it coming? (**retention cohorts, churn reasons, renewals**)
- Which exercises go with pain, or get swapped? (**pain rate, substitutions**)
- Is the coach keeping up? (**daily coach dashboard, waiting queue, response time**)

All data is **synthetic**, produced by a seeded Python simulator. No real
person, company or app is represented.

**Stack:** Python 3.12 · DuckDB · dbt Core · pytest · ruff · GitHub Actions · matplotlib

---

## Results

The numbers below come from the default run (600 students, Jan 2025 to Jun
2026). Because the data is simulated, the *findings* reflect assumptions
built into the generator. What the project shows is that the pipeline
**recovers** those patterns from messy raw data, with tests proving each step.

| | |
|---|---|
| ![Churn by early adherence](docs/img/churn_by_early_adherence.png) | ![Renewal by engagement](docs/img/renewal_by_engagement.png) |
| **Students who do half or less of their first month churn 86% of the time** vs. 46% for the most consistent quartile: a 4-week check-in is the cheapest retention lever. | **Access renewal follows engagement.** 80% renew after 9+ workouts in the last 28 days of the period; nobody renews after zero. |
| ![Onboarding funnel](docs/img/onboarding_funnel.png) | ![Coach response time](docs/img/coach_response_time.png) |
| **85% of signups reach a first workout.** The biggest loss is before the intake form; referrals convert best (89%), paid ads and organic search worst (79%). | **Replies slow down as the business grows**: from 21 h to 29 h for regular feedback and from 5 h to 13 h for pain reports, while active students went from 28 to 213 a month. |
| ![Retention, January vs. other months](docs/img/retention_january_vs_rest.png) | ![Strength gain by level](docs/img/strength_gain_by_level.png) |
| **January signups fade faster.** By month 6, 23% are still training vs. 39% of other cohorts. | **Beginners gain ~33% estimated 1RM in 24 weeks**, intermediates ~9%, advanced ~2%: the expected diminishing returns. |
| ![Pain relative risk](docs/img/pain_relative_risk.png) | |
| **Pain is 3.0 to 4.4 times more frequent in the joint an exercise stresses** when that exercise is in the session: a review list for the coach (correlation, not diagnosis). | |

**Exercise substitutions:** 6% of sets are done on a listed alternative,
rising to 14% for barbell and machine exercises at peak gym hours (vs. 4%
off-peak) and to 36% in the three weeks after pain in the joint the
exercise stresses.

**Banner campaigns:** a training-challenge banner on the workouts tab lifts
workouts per active student by about 3.5% vs. the weeks before it, against
0.3% for banners on the courses tab (the placebo): a net effect of about 3
points. A plain before/after hides it: the two campaigns that touch the
year-end holidays show −39% and +22% from seasonality alone, so they are
flagged and left out.

**Data quality**, measured against the ground truth of the injected errors:
**100%** of the 2,734 duplicate set logs removed and **99.5%** of the 443 load
typos (42.5 kg typed as 425) detected and repaired, with **zero false positives**.

---

## Architecture

```mermaid
flowchart LR
    G["Python simulator<br/>(seeded)"] -->|CSV export<br/>+ injected errors| L["Loader<br/>raw.* (all text)"]
    L --> S["dbt staging<br/>type · rename · dedupe"]
    S --> I["dbt intermediate<br/>load checks · activity · calendar"]
    I --> M["dbt marts<br/>dims · facts · analytics"]
    M --> C["Charts<br/>+ ad-hoc analyses"]
```

| Layer | Where | What it does |
|---|---|---|
| Source model | [`sql/source_schema.sql`](sql/source_schema.sql) | The app's operational schema: keys, foreign keys, check constraints. The generator's output is tested against it. |
| Generate | [`src/fitness_analytics/simulate.py`](src/fitness_analytics/simulate.py) | Students from signup to their last workout, with realistic behaviour (below). |
| Dirty | [`anomalies.py`](src/fitness_analytics/anomalies.py) | Injects sync duplicates and decimal-point typos and writes a manifest of what it injected. |
| Extract-Load | [`load.py`](src/fitness_analytics/load.py) | Lands every CSV in `raw.*` as text, untouched. |
| Transform | [`transform/`](transform/) | dbt: `staging` → `intermediate` → `marts`, with 208 data tests and unit tests. |
| Analyse | [`transform/analyses/`](transform/analyses/) · [`reports/`](reports/make_charts.py) | Business questions in SQL and the charts above. |

### Source data model

```mermaid
erDiagram
    students ||--o{ intake_submissions : sends
    students ||--o{ coaching_access : "is granted"
    students ||--o{ programs : "is prescribed"
    programs ||--|{ workouts : "A, B, C... (+ extra)"
    workouts ||--|{ workout_exercises : prescribes
    workout_exercises ||--o{ workout_exercise_alternatives : "may swap for"
    exercises ||--o{ workout_exercises : "used in"
    students ||--o{ sessions : performs
    workouts ||--o{ sessions : "performed as"
    sessions ||--o{ set_logs : logs
    workout_exercises ||--o{ set_logs : "set of"
    sessions ||--o| session_feedback : "optional, answered by the coach"
    in_app_banners
```

### Marts

| Model | Grain | Answers |
|---|---|---|
| `dim_students` | student | onboarding dates, wait for the first program, lifecycle (why they left), tenure, first-month adherence |
| `dim_exercises` | exercise | library attributes, joint it stresses |
| `fct_sessions` | session | volume, duration, completion, extra workout, sets logged, RPE, pain |
| `fct_set_logs` | set | exercise actually performed, clean load, reps, estimated 1RM (Epley) |
| `fct_feedback` | feedback | needs attention, hours to read, reply and resolve, handling status |
| `mart_onboarding_funnel` | channel × stage | signup → intake → access → program → first workout: conversion and days between steps |
| `mart_weekly_adherence` | student × week | sessions done / planned (rotation or fixed days, only with valid access) |
| `mart_exercise_progression` | student × exercise × week | best estimated 1RM vs. the first week |
| `mart_cohort_retention` | cohort × month | share of the cohort training in month N |
| `mart_access_renewals` | access period | renewed, not renewed, kept open, revoked; workouts in its last 28 days |
| `mart_exercise_substitution` | exercise | swap rate overall, at peak hours and after pain; most common replacement |
| `mart_pain_rate_monthly` | month | pain rate, with the feedback rate next to it |
| `mart_exercise_pain_rate` | exercise | relative risk of pain in the stressed joint |
| `mart_coach_daily_snapshot` | day | the coach's home screen each day: active students, waiting for the coach, programs ending in 7 days, workouts this week, recent signups and intake forms |
| `mart_coach_queue` | student | who waits for access, a first program or a new one, longest wait first |
| `mart_coach_response_monthly` | month | feedback needing attention, replies, median hours to reply (pain first), pending |
| `mart_banner_campaigns` | banner | workouts per active student per week during the campaign vs. before; courses-tab banners as placebo; holiday windows flagged |
| `mart_data_quality` | check | what was wrong in the raw data and what was done |

---

## How to run

Requirements: Python 3.11 or newer. No database server: DuckDB is a file.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -e .

python -m fitness_analytics.pipeline      # generate → load → dbt build (~1 min)
python reports/make_charts.py             # regenerate docs/img/*.png
pytest                                    # unit + end-to-end tests
```

Options: `--students 100` for a quicker run, `--seed 7` for another
synthetic population. The warehouse ends up in `data/warehouse.duckdb`:
open it with the DuckDB CLI, DBeaver or Power BI (ODBC). To explore the dbt
docs: `cd transform && dbt docs generate && dbt docs serve`.

---

## How the data is simulated

The generator ([`simulate.py`](src/fitness_analytics/simulate.py)) is a
week-by-week simulation driven by one `random.Random(seed)`, so a seed always
produces exactly the same dataset (a test checks this).

- **Onboarding.** Signup → intake form (paid-ads signups drop off more) →
  access granted by the coach → first program. The coach is never instant,
  never works on Sundays and gets slower as the business grows.
- **Access and renewals.** Access is granted for 1 to 12 months. At the end
  the student renews with a probability that grows with how much they trained
  in the previous weeks; some renew late, the coach sometimes keeps an access
  open after it expires or ends one early.
- **Programs.** 4 to 12 weeks, in rotation (A → B → C) or on fixed weekdays,
  sometimes with an extra workout outside the plan. Exercises may list up to
  two alternatives.
- **Strength.** Each student × exercise has a hidden one-rep max that grows
  with every session, with diminishing returns towards a ceiling that depends
  on level, and decays after breaks of more than 2 weeks. Reps per set come
  from the inverse Epley formula plus fatigue and noise.
- **Load choice.** Students use *double progression*: they add the smallest
  practical increment when every set reaches the top of the rep range, and
  back off when the first set misses the bottom. Loads are multiples of real
  plate and dumbbell steps.
- **Substitutions.** Students swap an exercise for a listed alternative when
  barbells and machines are taken at peak hours, and much more often when the
  joint it stresses has been sore.
- **Adherence and churn.** Each student has a latent consistency. Weekly
  attendance decays over time and drops during the holidays and after pain;
  the weekly risk of quitting rises with weak weeks and pain and depends on
  the acquisition channel and on the signup month.
- **Banner campaigns.** Every few weeks the coach runs a one- or two-week
  text banner: a training challenge on the workouts tab nudges attendance a
  little; a banner on the courses tab does not.
- **Optional logging.** A workout can be finished without logging any set, a
  load can be left at zero, pain can be reported without saying where.
- **Feedback.** Optional and skipped more over time. The coach reads and
  answers feedback with pain or a comment (pain first) and closes the rest in
  a weekly batch.
- **Dirty data.** About 1% of set logs are re-sent by a "sync retry" and
  0.2% of loads lose their decimal point. The ids go to
  `data/export/_anomalies.json`.

---

## Decisions

- **DuckDB instead of a Postgres server.** The whole warehouse is one file,
  so anyone can clone and run the project in a minute, and CI needs no
  service container. The SQL is ANSI-style, and the source schema runs on
  Postgres unchanged.
- **dbt for transformations.** Lineage, documentation and tests live next to
  the SQL. Layers follow the dbt convention: `staging` (1:1 with sources,
  typed), `intermediate` (reusable logic), `marts` (business-facing).
- **ELT with an all-text raw layer.** The loader never fails on a bad value.
  Typing happens in staging, where it is versioned and tested.
- **Deduplicate on the natural key.** A set is (session, prescribed exercise,
  set number). The first copy received wins. A source test documents the
  raw problem as a *warning* rather than hiding it.
- **Repair typos only when the fix is unambiguous.** A load above 3× the
  student's median for that exercise is an outlier. It is divided by 10 if
  that brings it back into range, otherwise excluded. A load of zero means
  "not informed", not 0 kg. Thresholds are dbt `vars`.
- **Analyse the exercise actually performed.** When a set was done on an
  alternative, strength and pain analyses use the alternative; substitution
  analysis keeps the prescribed one.
- **A calendar of planned sessions.** Planned sessions come from a student ×
  day calendar: a rotation is prorated (sessions per week / 7), fixed days
  count 1 on their weekdays, extra workouts are never planned, and days
  without valid access (a gap between two access periods) don't count as
  missed. The calendar runs to the end of the data, so a student who quits
  inside the first month is measured over the full 28 days.
- **Churn with a reason.** A student is churned after 28 days without
  training (configurable). Access data then tells why: stopped training while
  still having access, access not renewed, or access ended by the coach.
  Recent students are censored, not counted as retained or churned.
- **Rates with the right denominator.** Pain rate uses sessions with feedback
  (feedback is optional) and shows the feedback rate next to it; the funnel
  leaves out signups younger than 30 days; feedback still unanswered at the
  end of the data is "pending", not dropped.

## Tests

| Kind | Where | Examples |
|---|---|---|
| dbt generic tests | `models/**/_*.yml` | unique, not_null, relationships, accepted_values, custom `between` and `unique_combination` |
| dbt singular tests | [`transform/tests/`](transform/tests/) | no session before signup or without valid access, no overlapping programs or access periods, onboarding steps in order, swaps only to listed alternatives, one banner per tab at a time, fixed-day workouts on their weekdays, volume reconciles between facts |
| dbt unit tests | `_app__models.yml`, `_int__models.yml` | dedup keeps the first copy; 425 → 42.5, 4000 → excluded, 0 → not informed |
| Source contract | [`tests/test_source_schema.py`](tests/test_source_schema.py) | generated data satisfies every constraint; duplicates, huge loads and invalid feedback violate it |
| Generator | [`tests/test_generator.py`](tests/test_generator.py) | determinism, onboarding order, valid access, fixed days, coach timestamps, loads go up for students who keep training |
| End to end | [`tests/test_pipeline.py`](tests/test_pipeline.py) | full pipeline; cleaning recall ≥ 95% and false positives ≤ 5% against the manifest |

## What I would do in production

- Incremental models for `set_logs` (the largest table) and partitioning by date.
- Source freshness checks and alerting on test failures.
- Orchestration (Airflow or Dagster) with one asset per layer.
- Postgres or a cloud warehouse as the target, and a semantic layer or a BI
  model (Power BI) on top of the marts.
- Survival analysis (Kaplan-Meier) instead of plain churn rates to handle
  censoring, and a churn-risk score from first-month adherence.

## Project layout

```
sql/source_schema.sql        operational schema (the contract)
src/fitness_analytics/       generator, anomalies, export, loader, pipeline
transform/                   dbt project (models, tests, macros, analyses)
reports/make_charts.py       charts used in this README
tests/                       pytest suite
.github/workflows/ci.yml     lint + tests + full pipeline on every push
```

## License

MIT. The data is synthetic.
