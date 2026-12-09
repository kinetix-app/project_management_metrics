"""Cost, earned value and dedicated hours of a sprint.

Reads issues_enriched.json, writes the PNGs plus metrics.json into the output
folder, and uses the metrics.json of previous days to draw the evolution.
"""

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import matplotlib.dates as mdates


DATA_FILE = Path("issues_enriched.json")
OUTPUT_DIR = Path("charts")
TIMEZONE = ZoneInfo("Europe/Madrid")
HOURLY_RATE = 22  # EUR per hour, as in the sprint reviews

# Project budget set in Sprint 0, and the cumulative values of the previous
# sprints as presented in the Sprint 2 review ("Cost and earned value" slide)
PROJECT_BAC = 9000
PREVIOUS_SPRINTS = {3: {"PV": 7525, "EV": 6748, "AC": 5918}}

INDICATORS = (
    ("PV (Planned Value)", "PV"),
    ("EV (Earned Value)", "EV"),
    ("AC (Actual Cost)", "AC"),
    ("BAC (Budget at Completion)", "BAC"),
    ("EAC (Estimate at Completion)", "EAC"),
    ("ETC (Estimate to Completion)", "ETC"),
    ("VAC (Variance at Completion)", "VAC"),
    ("CPI (Cost Performance Index)", "CPI"),
    ("SPI (Schedule Performance Index)", "SPI"),
)


def local_date(value):
    if not value:
        return None
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return moment.astimezone(TIMEZONE).date()


def plain_date(value):
    return date.fromisoformat(value[:10]) if value else None


def load_issues():
    with DATA_FILE.open(encoding="utf-8") as f:
        return [issue for issue in json.load(f) if issue.get("createdAt")]


def sprint_range(issues, sprint_number):
    for issue in issues:
        sprint = issue.get("sprint") or {}
        if sprint.get("title") == f"Sprint {sprint_number}":
            start = date.fromisoformat(sprint["startDate"])
            return start, start + timedelta(days=sprint["duration"] - 1)
    raise ValueError(f"No issues found for Sprint {sprint_number}.")


def select_issues(issues, sprint_number, start, end):
    """Issues of the sprint, plus those without sprint closed during it."""
    selected = []
    for issue in issues:
        sprint = issue.get("sprint")
        if sprint:
            if sprint["title"] == f"Sprint {sprint_number}":
                selected.append(issue)
        else:
            closed = local_date(issue.get("closedAt"))
            if closed and start <= closed <= end:
                selected.append(issue)
    return selected


def label(issue):
    return f"{issue['repositoryName'].split('/')[-1]}#{issue['issueNumber']}"


def calculate(issues, sprint_number, start, end, day):
    """Earned value indicators at the end of `day`."""
    # Cancelled work leaves the scope, but the hours spent on it are still cost
    cancelled = [
        i for i in issues if i.get("stateReason") in ("NOT_PLANNED", "DUPLICATE")
    ]
    scope = [i for i in issues if i not in cancelled]

    known = [
        i["expectedHours"] for i in scope if i.get("expectedHours") is not None
    ]
    mean = sum(known) / len(known) if known else 0

    rows = []
    for issue in scope:
        expected = issue.get("expectedHours")
        closed = local_date(issue.get("closedAt"))
        # Without target date, the work is planned for the end of the sprint
        target = plain_date(issue.get("plannedEnd")) or end
        rows.append({
            "issue": label(issue),
            "title": issue["title"],
            "status": issue.get("status"),
            "assignees": issue.get("assignees", []),
            "expectedHours": mean if expected is None else expected,
            "expectedIsMean": expected is None,
            "spentHours": issue.get("spentHours"),
            "target": min(max(target, start), end).isoformat(),
            "closed": closed.isoformat() if closed and closed <= day else None,
        })

    bac_hours = sum(r["expectedHours"] for r in rows)
    pv_hours = sum(
        r["expectedHours"] for r in rows if r["target"] <= day.isoformat()
    )
    ev_hours = sum(r["expectedHours"] for r in rows if r["closed"])
    ac_hours = sum(i.get("spentHours") or 0 for i in issues)

    bac, pv, ev, ac = (
        h * HOURLY_RATE for h in (bac_hours, pv_hours, ev_hours, ac_hours)
    )
    cpi = ev / ac if ac else None
    spi = ev / pv if pv else None
    eac = bac / cpi if cpi else None

    return {
        "date": day.isoformat(),
        "sprint": sprint_number,
        "sprintStart": start.isoformat(),
        "sprintEnd": end.isoformat(),
        "hourlyRate": HOURLY_RATE,
        "hours": {
            "planned": pv_hours,
            "earned": ev_hours,
            "spent": ac_hours,
            "budget": bac_hours,
        },
        "PV": pv,
        "EV": ev,
        "AC": ac,
        "BAC": bac,
        "CPI": cpi,
        "SPI": spi,
        "EAC": eac,
        "ETC": eac - ac if eac is not None else None,
        "VAC": bac - eac if eac is not None else None,
        "issuesClosed": sum(1 for r in rows if r["closed"]),
        "issuesTotal": len(rows),
        "warnings": {
            "withoutExpectedHours": [
                r["issue"] for r in rows if r["expectedIsMean"]
            ],
            "closedWithoutSpentHours": [
                r["issue"] for r in rows
                if r["closed"] and r["spentHours"] is None
            ],
            "cancelled": [label(i) for i in cancelled],
        },
        "issues": rows,
    }


def cumulative(metrics):
    """Project totals: previous sprints plus this one, against the project BAC."""
    previous = PREVIOUS_SPRINTS.get(metrics["sprint"])
    if previous is None:
        return None

    pv, ev, ac = (previous[key] + metrics[key] for key in ("PV", "EV", "AC"))
    cpi = ev / ac if ac else None
    eac = PROJECT_BAC / cpi if cpi else None

    return {
        "PV": pv,
        "EV": ev,
        "AC": ac,
        "BAC": PROJECT_BAC,
        "CPI": cpi,
        "SPI": ev / pv if pv else None,
        "EAC": eac,
        "ETC": eac - ac if eac is not None else None,
        "VAC": PROJECT_BAC - eac if eac is not None else None,
        "previousSprints": previous,
    }


def load_history(charts_dir, current):
    """Daily metrics of the same sprint, ordered by date, ending in current."""
    history = {}
    for path in charts_dir.glob("????-??-??/metrics.json"):
        metrics = json.loads(path.read_text(encoding="utf-8"))
        if (
            metrics["sprint"] == current["sprint"]
            and metrics["date"] < current["date"]
        ):
            history[metrics["date"]] = metrics
    history[current["date"]] = current
    return [history[key] for key in sorted(history)]


def euros(value):
    if value is None:
        return "—"
    return f"{'−' if value < 0 else ''}€{abs(value):,.0f}"


def ratio(value):
    return "—" if value is None else f"{value:.2f}"


def save(fig, path):
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Chart generated: {path}")


def format_dates(fig, ax):
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %Y"))
    ax.set_xlabel("Date")
    ax.grid(alpha=0.25)
    fig.autofmt_xdate()


def plot_indicators(m, path):
    hours = m["hours"]
    columns = [m]
    labels = ["Indicator", f"Sprint {m['sprint']}"]
    widths = [0.65, 0.35]
    if m.get("cumulative"):
        columns.append(m["cumulative"])
        labels.append("Cumulative")
        widths = [0.5, 0.25, 0.25]

    rows = [
        [name] + [
            ratio(column[key]) if key in ("CPI", "SPI") else euros(column[key])
            for column in columns
        ]
        for name, key in INDICATORS
    ]

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axis("off")
    ax.set_title(f"Sprint {m['sprint']} — Cost and earned value ({m['date']})")
    table = ax.table(
        cellText=rows,
        colLabels=labels,
        colWidths=widths,
        cellLoc="left",
        loc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 1.7)
    for column in range(len(labels)):
        table[0, column].set_text_props(weight="bold")
        table[0, column].set_facecolor("lightgray")

    notes = [
        f"Sprint {m['sprint']}: planned {hours['planned']:.1f} h · "
        f"earned {hours['earned']:.1f} h · spent {hours['spent']:.1f} h · "
        f"budget {hours['budget']:.1f} h · €{m['hourlyRate']}/h"
    ]
    if m.get("cumulative"):
        notes.append(
            "Cumulative: previous sprints as presented in the Sprint 2 review "
            f"+ Sprint {m['sprint']}, against the Sprint 0 budget"
        )
    ax.text(0.5, -0.1, "\n".join(notes), transform=ax.transAxes, ha="center")
    save(fig, path)


def plot_earned_value(history, path):
    current = history[-1]
    start = date.fromisoformat(current["sprintStart"])
    end = date.fromisoformat(current["sprintEnd"])
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    planned = [
        current["hourlyRate"] * sum(
            r["expectedHours"] for r in current["issues"]
            if r["target"] <= day.isoformat()
        )
        for day in days
    ]
    samples = [date.fromisoformat(m["date"]) for m in history]

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.step(days, planned, where="post", linestyle="--", color="gray",
            label="PV (current plan)")
    ax.plot(samples, [m["EV"] for m in history], marker="o", markersize=4,
            linewidth=2, label="EV")
    ax.plot(samples, [m["AC"] for m in history], marker="o", markersize=4,
            linewidth=2, label="AC")
    ax.axhline(current["BAC"], color="black", linewidth=1, linestyle=":",
               label="BAC")
    ax.set_title(f"Sprint {current['sprint']} — Earned value ({current['date']})")
    ax.set_ylabel("Cost (€)")
    ax.set_ylim(bottom=0)
    ax.legend()
    format_dates(fig, ax)
    save(fig, path)


def plot_hours(history, path):
    current = history[-1]
    samples = [date.fromisoformat(m["date"]) for m in history]
    spent = [m["hours"]["spent"] for m in history]

    fig, ax = plt.subplots(figsize=(12, 6))
    # The first sample has no previous day, so its increment is unknown
    ax.bar(samples[1:], [b - a for a, b in zip(spent, spent[1:])],
           width=0.6, color="lightgray", label="Logged since previous sample")
    ax.plot(samples, spent, marker="o", markersize=4, linewidth=2,
            label="Spent hours (cumulative)")
    ax.plot(samples, [m["hours"]["earned"] for m in history], marker="o",
            markersize=4, linewidth=2, label="Earned hours (closed issues)")
    ax.plot(samples, [m["hours"]["budget"] for m in history], color="black",
            linewidth=1, linestyle=":", marker=".", label="Expected hours (total)")
    ax.set_xlim(
        date.fromisoformat(current["sprintStart"]) - timedelta(days=1),
        date.fromisoformat(current["sprintEnd"]) + timedelta(days=1),
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title(f"Sprint {current['sprint']} — Dedicated hours ({current['date']})")
    ax.set_ylabel("Hours")
    ax.legend()
    format_dates(fig, ax)
    save(fig, path)


def main():
    parser = argparse.ArgumentParser(
        description="Calculate cost and earned value of a sprint"
    )
    parser.add_argument("--sprint", type=int, required=True)
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=datetime.now(TIMEZONE).date(),
        help="Sample date (default: today)",
    )
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="Default: charts/<date>")
    args = parser.parse_args()

    issues = load_issues()
    start, end = sprint_range(issues, args.sprint)
    selected = select_issues(issues, args.sprint, start, end)
    metrics = calculate(selected, args.sprint, start, end, args.date)
    metrics["cumulative"] = cumulative(metrics)

    output_dir = args.output_dir or OUTPUT_DIR / args.date.isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)
    history = load_history(output_dir.parent, metrics)

    suffix = f"sprint{args.sprint}.png"
    plot_indicators(metrics, output_dir / f"indicators_{suffix}")
    plot_earned_value(history, output_dir / f"earned_value_{suffix}")
    plot_hours(history, output_dir / f"hours_{suffix}")
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    for key in ("PV", "EV", "AC", "BAC", "EAC", "ETC", "VAC"):
        print(f"{key}: {euros(metrics[key])}")
    print(f"CPI: {ratio(metrics['CPI'])}  SPI: {ratio(metrics['SPI'])}")
    total = metrics["cumulative"]
    if total:
        print("Cumulative: " + "  ".join(
            f"{key}: {ratio(total[key]) if key in ('CPI', 'SPI') else euros(total[key])}"
            for _, key in INDICATORS
        ))
    for key, names in metrics["warnings"].items():
        if names:
            print(f"Warning, {key}: {', '.join(names)}")


if __name__ == "__main__":
    main()
