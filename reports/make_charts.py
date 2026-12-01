"""Render the README charts from the marts (run the pipeline first).

python reports/make_charts.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import matplotlib
import matplotlib.dates

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
OUT = ROOT / "docs" / "img"

SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_2 = "#52514e"
GRID = "#e4e3df"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]  # fixed categorical order


def _style(ax, title: str, subtitle: str) -> None:
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, length=0, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.figure.text(0.06, 0.95, title, fontsize=13, color=TEXT, weight="bold", va="top")
    ax.figure.text(0.06, 0.885, subtitle, fontsize=9.5, color=TEXT_2, va="top")


def _percent_axis(ax) -> None:
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))


def _save(fig, name: str, left: float = 0.1) -> None:
    fig.subplots_adjust(top=0.8, left=left, right=0.86, bottom=0.14)
    fig.savefig(OUT / name, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def retention(con) -> None:
    rows = con.sql(
        """
        select case when month(cohort_month) = 1 then 'January signups' else 'Other months' end,
               month_number, sum(active_students) / sum(cohort_size)
        from marts.mart_cohort_retention
        where month_number <= 12
        group by all order by 1, 2
        """
    ).fetchall()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for color, group in zip(SERIES, ("Other months", "January signups"), strict=False):
        points = [(m, r) for g, m, r in rows if g == group]
        xs, ys = zip(*points, strict=True)
        ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=4)
        ax.annotate(
            f"{group}\n{ys[-1]:.0%}",
            (xs[-1], ys[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            color=TEXT,
            fontsize=9,
            va="center",
        )
    ax.legend(
        ["Other months", "January signups"],
        frameon=False,
        fontsize=9,
        labelcolor=TEXT_2,
        loc="lower left",
    )
    _percent_axis(ax)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Months since signup", color=TEXT_2, fontsize=9)
    _style(
        ax,
        "January signups fade faster",
        "Share of each signup cohort that trained at least once in month N",
    )
    _save(fig, "retention_january_vs_rest.png")


def early_adherence(con) -> None:
    rows = con.sql(
        """
        with q as (select *, ntile(4) over (order by early_adherence_rate) as quartile
                   from marts.dim_students where early_adherence_rate is not null)
        select quartile, min(early_adherence_rate), max(early_adherence_rate),
               avg(is_churned::int)
        from q group by 1 order by 1
        """
    ).fetchall()
    labels = [f"Q{q}\n{lo:.0%}–{hi:.0%}" for q, lo, hi, _ in rows]
    values = [r[3] for r in rows]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar(labels, values, color=SERIES[0], width=0.55)
    for bar, value in zip(bars, values, strict=True):
        ax.annotate(
            f"{value:.0%}",
            (bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            color=TEXT,
            fontsize=10,
        )
    _percent_axis(ax)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Adherence in the first 28 days (quartiles)", color=TEXT_2, fontsize=9)
    _style(
        ax,
        "The first month predicts churn",
        "Churn rate by adherence quartile in the first 4 weeks of training",
    )
    _save(fig, "churn_by_early_adherence.png")


def strength(con) -> None:
    rows = con.sql(
        """
        select s.experience_level_at_signup, p.exposure_week,
               median(p.pct_change_from_baseline)
        from marts.mart_exercise_progression p
        join marts.dim_students s using (student_id)
        where p.exposure_week <= 24
        group by all order by 1, 2
        """
    ).fetchall()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    levels = ("beginner", "intermediate", "advanced")
    for color, level in zip(SERIES, levels, strict=True):
        points = [(w, g) for lv, w, g in rows if lv == level]
        xs, ys = zip(*points, strict=True)
        ax.plot(xs, ys, color=color, linewidth=2)
        ax.annotate(
            f"{level.capitalize()}\n+{ys[-1]:.0%}",
            (xs[-1], ys[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            color=TEXT,
            fontsize=9,
            va="center",
        )
    ax.legend(
        [lv.capitalize() for lv in levels],
        frameon=False,
        fontsize=9,
        labelcolor=TEXT_2,
        loc="upper left",
    )
    _percent_axis(ax)
    ax.set_xlabel("Weeks training the exercise", color=TEXT_2, fontsize=9)
    _style(
        ax,
        "Beginners gain strength fastest",
        "Median change in estimated 1RM vs. the first week, per student and exercise",
    )
    _save(fig, "strength_gain_by_level.png")


def pain(con) -> None:
    rows = con.sql(
        """
        select exercise_name || ' (' || replace(stress_area, '_', ' ') || ')', relative_risk
        from marts.mart_exercise_pain_rate
        where sessions_with >= 200
        order by relative_risk desc limit 8
        """
    ).fetchall()[::-1]
    labels, values = zip(*rows, strict=True)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(labels, values, color=SERIES[0], height=0.55)
    ax.axvline(1, color=TEXT_2, linewidth=1, linestyle="--")
    for y, value in enumerate(values):
        ax.annotate(
            f"{value:.1f}×",
            (value, y),
            xytext=(4, 0),
            textcoords="offset points",
            color=TEXT,
            fontsize=9,
            va="center",
        )
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    _style(
        ax,
        "Exercises to review with students",
        "Pain in the stressed joint vs. sessions without the exercise (1× = same risk)",
    )
    ax.grid(axis="y", visible=False)
    _save(fig, "pain_relative_risk.png", left=0.36)


def _bar_labels(ax, bars, values, fmt: str, horizontal: bool = False) -> None:
    for bar, value in zip(bars, values, strict=True):
        if horizontal:
            xy = (bar.get_width(), bar.get_y() + bar.get_height() / 2)
            ax.annotate(
                fmt.format(value),
                xy,
                xytext=(4, 0),
                textcoords="offset points",
                color=TEXT,
                fontsize=9,
                va="center",
            )
        else:
            xy = (bar.get_x() + bar.get_width() / 2, bar.get_height())
            ax.annotate(
                fmt.format(value),
                xy,
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                color=TEXT,
                fontsize=10,
            )


def funnel(con) -> None:
    rows = con.sql(
        """
        select stage, share_of_signups from marts.mart_onboarding_funnel
        where acquisition_channel = 'all' order by stage_order desc
        """
    ).fetchall()
    names = {
        "signed_up": "Signed up",
        "intake_submitted": "Intake form sent",
        "access_granted": "Access granted",
        "program_assigned": "Program assigned",
        "first_workout": "First workout",
    }
    labels = [names[s] for s, _ in rows]
    values = [v for _, v in rows]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.barh(labels, values, color=SERIES[0], height=0.55)
    _bar_labels(ax, bars, values, "{:.0%}", horizontal=True)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlim(0, 1.1)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    _style(
        ax,
        "Most drop-off happens before the intake form",
        "Share of signups reaching each onboarding step (signups 30+ days old)",
    )
    ax.grid(axis="y", visible=False)
    _save(fig, "onboarding_funnel.png", left=0.24)


def renewals(con) -> None:
    rows = con.sql(
        """
        select case when sessions_last_28_days = 0 then '0'
                    when sessions_last_28_days <= 4 then '1-4'
                    when sessions_last_28_days <= 8 then '5-8'
                    else '9+' end as bucket,
               avg((outcome = 'renewed')::int)
        from marts.mart_access_renewals
        where outcome in ('renewed', 'not_renewed')
        group by 1 order by 1
        """
    ).fetchall()
    labels = [b for b, _ in rows]
    values = [v for _, v in rows]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar(labels, values, color=SERIES[0], width=0.55)
    _bar_labels(ax, bars, values, "{:.0%}")
    _percent_axis(ax)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Workouts in the last 28 days of the access period", color=TEXT_2, fontsize=9)
    _style(
        ax,
        "Students who keep training renew",
        "Renewal rate of access periods, by workouts done before they ended",
    )
    _save(fig, "renewal_by_engagement.png")


def coach_response(con) -> None:
    rows = con.sql(
        """
        select month_start, median_hours_to_reply_pain, median_hours_to_reply_other
        from marts.mart_coach_response_monthly
        where median_hours_to_reply_pain is not null
        order by month_start
        """
    ).fetchall()
    months = [r[0] for r in rows]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    series = (("Other feedback", 2), ("Pain reports", 1))
    for color, (label, index) in zip(SERIES, series, strict=False):
        ys = [r[index] for r in rows]
        ax.plot(months, ys, color=color, linewidth=2, marker="o", markersize=3)
        ax.annotate(
            f"{label}\n{ys[-1]:.0f} h",
            (months[-1], ys[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            color=TEXT,
            fontsize=9,
            va="center",
        )
    ax.legend(
        [s[0] for s in series], frameon=False, fontsize=9, labelcolor=TEXT_2, loc="upper left"
    )
    ax.set_ylim(bottom=0)
    ax.set_ylabel("Median hours to reply", color=TEXT_2, fontsize=9)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %y"))
    _style(
        ax,
        "Replies slow down as the business grows",
        "Median hours from feedback to the coach's reply, by month",
    )
    _save(fig, "coach_response_time.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        retention(con)
        early_adherence(con)
        strength(con)
        pain(con)
        funnel(con)
        renewals(con)
        coach_response(con)
    print(f"Charts written to {OUT}")


if __name__ == "__main__":
    main()
