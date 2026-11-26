# Fitness Coaching Analytics

[![CI](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml)
· **English** · [Português](README.pt-BR.md)

End-to-end analytics project for a (fictional) **online strength-training
coaching service**. A coach prescribes training programs, students follow them
in an app and log every set. This repository turns that raw app export into
tested, documented tables that answer business questions:

- Are students training as planned? (**weekly adherence**)
- Are they getting stronger? (**load progression per exercise**)
- Who quits, and can we see it coming? (**retention cohorts and churn**)
- Which exercises go with pain reports? (**pain rate**)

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
| ![Churn by early adherence](docs/img/churn_by_early_adherence.png) | ![Retention, January vs. other months](docs/img/retention_january_vs_rest.png) |
| **Students who miss more than half of their first month churn 88% of the time** vs. 34% for the most consistent quartile: a 4-week check-in is the cheapest retention lever. | **January signups churn faster.** By month 6, 23% are still training vs. 52% of other cohorts. |
| ![Strength gain by level](docs/img/strength_gain_by_level.png) | ![Pain relative risk](docs/img/pain_relative_risk.png) |
| **Beginners gain ~32% estimated 1RM in 24 weeks**, intermediates ~7%, advanced ~2%, the expected diminishing returns. | **Pain is 2.4 to 4.5 times more frequent in the joint an exercise stresses** when that exercise is in the session: a review list for the coach (correlation, not diagnosis). |

**Data quality**, measured against the ground truth of the injected errors:
**100%** of the 3,979 duplicate set logs removed and **100%** of the 672 load
typos (42.5 kg typed as 425) detected and repaired, with **zero false positives**.

---

## Architecture

```mermaid
flowchart LR
    G["Python simulator<br/>(seeded)"] -->|CSV export<br/>+ injected errors| L["Loader<br/>raw.* (all text)"]
    L --> S["dbt staging<br/>type · rename · dedupe"]
    S --> I["dbt intermediate<br/>load checks · activity · weeks"]
    I --> M["dbt marts<br/>dims · facts · analytics"]
    M --> C["Charts<br/>+ ad-hoc analyses"]
```

| Layer | Where | What it does |
|---|---|---|
| Source model | [`sql/source_schema.sql`](sql/source_schema.sql) | The app's operational schema: keys, foreign keys, check constraints. The generator's output is tested against it. |
| Generate | [`src/fitness_analytics/simulate.py`](src/fitness_analytics/simulate.py) | Students, programs, sessions, sets and feedback, with realistic behaviour (below). |
| Dirty | [`anomalies.py`](src/fitness_analytics/anomalies.py) | Injects sync duplicates and decimal-point typos and writes a manifest of what it injected. |
| Extract-Load | [`load.py`](src/fitness_analytics/load.py) | Lands every CSV in `raw.*` as text, untouched. |
| Transform | [`transform/`](transform/) | dbt: `staging` → `intermediate` → `marts`, with 131 data tests and unit tests. |
| Analyse | [`transform/analyses/`](transform/analyses/) · [`reports/`](reports/make_charts.py) | Business questions in SQL and the charts above. |

### Source data model

```mermaid
erDiagram
    students ||--o{ programs : "is prescribed"
    programs ||--|{ workouts : "A, B, C..."
    workouts ||--|{ workout_exercises : prescribes
    exercises ||--o{ workout_exercises : "used in"
    students ||--o{ sessions : performs
    workouts ||--o{ sessions : "performed as"
    sessions ||--o{ set_logs : logs
    workout_exercises ||--o{ set_logs : "set of"
    sessions ||--o| session_feedback : "optional"
```

### Marts

| Model | Grain | Answers |
|---|---|---|
| `dim_students` | student | cohort, churn status, tenure, adherence in the first 28 days |
| `dim_exercises` | exercise | library attributes, joint it stresses |
| `fct_sessions` | session | volume, duration, completion, RPE, pain |
| `fct_set_logs` | set | clean load, reps, estimated 1RM (Epley) |
| `mart_weekly_adherence` | student × week | sessions done / planned (prorated) |
| `mart_exercise_progression` | student × exercise × week | best estimated 1RM vs. the first week |
| `mart_cohort_retention` | cohort × month | share of the cohort training in month N |
| `mart_pain_rate_monthly` | month | pain rate, with the feedback rate next to it |
| `mart_exercise_pain_rate` | exercise | relative risk of pain in the stressed joint |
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

- **Strength.** Each student × exercise has a hidden one-rep max that grows
  with every session, with diminishing returns towards a ceiling that depends
  on level, and decays after breaks of more than 2 weeks. Reps per set come
  from the inverse Epley formula plus fatigue and noise.
- **Load choice.** Students use *double progression*: they add the smallest
  practical increment when every set reaches the top of the rep range, and
  back off when the first set misses the bottom. Loads are multiples of real
  plate and dumbbell steps.
- **Adherence.** Each student has a latent consistency. Weekly attendance
  decays over time and drops during the holidays and after pain.
- **Churn.** A weekly dropout risk that rises with weak weeks, pain and low
  consistency, and depends on the acquisition channel (referrals stay longer,
  paid ads churn more) and on the signup month.
- **Feedback.** Optional and skipped more over time; pain is more likely for
  students with an injury history and in sessions with joint-stressing
  exercises.
- **Dirty data.** About 1% of set logs are re-sent by a "sync retry" and
  0.2% of loads lose their decimal point. The ids go to
  `data/export/_anomalies.json`.

---

## Decisions

- **DuckDB instead of a Postgres server.** The whole warehouse is one file,
  so anyone can clone and run the project in a minute, and CI needs no
  service container. The SQL is ANSI-style, and the source schema runs on
  Postgres almost unchanged.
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
  that brings it back into range, otherwise excluded. Thresholds are dbt
  `vars`.
- **Behavioural churn.** The export has no billing data, so a student is
  churned after 28 days without training (configurable). Recent students are
  censored, not counted as retained or churned.
- **Adherence that is fair to the student.** Planned sessions are prorated
  when a program starts mid-week. Extra sessions are capped at 100% so they
  don't hide missed weeks. The adherence window of a churned student ends at
  the last workout, so churn is not counted twice. Early adherence always
  uses the full first 28 days, which avoids a bias where someone who trains
  one week and quits would look 100% adherent.
- **Pain rate on sessions with feedback only**, with the feedback rate shown
  next to it, because feedback is optional.

## Tests

| Kind | Where | Examples |
|---|---|---|
| dbt generic tests | `models/**/_*.yml` | unique, not_null, relationships, accepted_values, custom `between` and `unique_combination` |
| dbt singular tests | [`transform/tests/`](transform/tests/) | no session before signup, no overlapping programs, sessions inside the program period, volume reconciles between facts |
| dbt unit tests | `_app__models.yml`, `_int__models.yml` | dedup keeps the first copy; 425 → 42.5 and 4000 → excluded |
| Source contract | [`tests/test_source_schema.py`](tests/test_source_schema.py) | generated data satisfies every constraint; duplicates violate it |
| Generator | [`tests/test_generator.py`](tests/test_generator.py) | determinism, invariants, loads go up for students who keep training |
| End to end | [`tests/test_pipeline.py`](tests/test_pipeline.py) | full pipeline; cleaning recall ≥ 95% and false positives ≤ 5% against the manifest |

## What I would do in production

- Incremental models for `set_logs` (the largest table) and partitioning by date.
- Source freshness checks and alerting on test failures.
- Orchestration (Airflow or Dagster) with one asset per layer.
- Postgres or a cloud warehouse as the target, and a semantic layer or a BI
  model (Power BI) on top of the marts.
- Survival analysis (Kaplan-Meier) instead of plain churn rates to handle
  censoring.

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
