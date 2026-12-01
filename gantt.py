
import argparse
import json
from datetime import date, datetime
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Patch


DATA_FILE = Path("issues_enriched.json")
OUTPUT_DIR = Path("charts")


def parse_date(value):
    if not value:
        return None
    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    ).date()


def load_issues():
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def select_issues(issues, sprint_number):
    if sprint_number is None:
        return issues

    sprint_name = f"Sprint {sprint_number}"

    return [
        issue for issue in issues
        if (issue.get("sprint") or {}).get("title") == sprint_name
    ]


def get_planned_dates(issue):
    return (
        parse_date(issue.get("plannedStart")),
        parse_date(issue.get("plannedEnd")),
    )


def generate_gantt(issues, title, filename, output_dir=OUTPUT_DIR):
    if not issues:
        raise ValueError("No issues found.")

    rows = []

    for issue in issues:
        actual_start = parse_date(issue.get("actualStart"))
        actual_end = parse_date(issue.get("actualEnd"))

        planned_start, planned_end = get_planned_dates(issue)

        assignees = ", ".join(issue.get("assignees", []))
        issue_number = issue.get("issueNumber", "?")

        repository = issue.get("repositoryName", "").split("/")[-1]
        name = f"{repository}#{issue_number} {issue['title']}"

        if len(name) > 48:
            name = name[:45] + "..."

        if assignees:
            name += f" ({assignees})"

        missing = []
        if not (planned_start and planned_end):
            missing.append("planned incomplete")
        if not (actual_start and actual_end):
            missing.append(
                "actual: ongoing" if actual_start and issue.get("state") == "OPEN"
                else "actual incomplete"
            )
        if issue.get("statusHistoryComplete") is False:
            missing.append("partial status history")
        if missing:
            name += " [" + "; ".join(missing) + "]"

        rows.append({
            "name": name,
            "actual_start": actual_start,
            "actual_end": actual_end,
            "planned_start": planned_start,
            "planned_end": planned_end,
        })

    rows.sort(key=lambda x: x["planned_start"] or x["actual_start"] or date.max)

    height = max(6, len(rows) * 0.42)
    fig, ax = plt.subplots(figsize=(15, height))

    for index, item in enumerate(rows):
        y = index

        planned_start = item["planned_start"]
        planned_end = item["planned_end"]

        # Fechas planificadas
        if planned_start and planned_end:
            ax.barh(
                y - 0.16,
                max((planned_end - planned_start).days + 1, 1),
                left=mdates.date2num(planned_start),
                height=0.25,
                color="lightgray",
            )

        # Fechas observadas en GitHub
        actual_start = item["actual_start"]
        actual_end = item["actual_end"]

        if actual_start and actual_end:
            ax.barh(
                y + 0.16,
                max((actual_end - actual_start).days + 1, 1),
                left=mdates.date2num(actual_start),
                height=0.25,
                color="steelblue",
            )
        elif actual_start:
            ax.plot(actual_start, y + 0.16, marker=">", color="steelblue")
        elif actual_end:
            ax.plot(actual_end, y + 0.16, marker="|", color="steelblue")

        if planned_start and not planned_end:
            ax.plot(planned_start, y - 0.16, marker="|", color="gray")
        elif planned_end and not planned_start:
            ax.plot(planned_end, y - 0.16, marker="|", color="gray")

    if not any(
        row[key] for row in rows
        for key in ("planned_start", "planned_end", "actual_start", "actual_end")
    ):
        ax.text(0.5, 0.5, "No planned or actual dates available",
                transform=ax.transAxes, ha="center")
        ax.set_xlim(0, 1)

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(
        [row["name"] for row in rows],
        fontsize=8,
    )

    ax.invert_yaxis()
    ax.set_title(f"{title} — Gantt Chart")
    ax.set_xlabel("Date")

    ax.xaxis_date()
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(
        mdates.DateFormatter("%d %b %Y")
    )

    ax.grid(axis="x", alpha=0.25)

    ax.legend(
        handles=[
            Patch(color="lightgray", label="Planned"),
            Patch(color="steelblue", label="Actual: In progress → closed"),
        ],
        loc="upper right",
    )

    fig.autofmt_xdate()
    fig.tight_layout()

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename

    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.show()
    plt.close(fig)

    planned_count = sum(
        1
        for row in rows
        if row["planned_start"] is not None
        and row["planned_end"] is not None
    )

    print(f"\nChart generated: {output_path}")
    print(f"Issues displayed: {len(rows)}")
    print(f"Issues with planned dates: {planned_count}")
    actual_count = sum(
        bool(row["actual_start"] and row["actual_end"]) for row in rows
    )
    print(f"Issues with complete actual dates: {actual_count}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate a GitHub Projects Gantt Chart"
    )

    group = parser.add_mutually_exclusive_group(required=True)

    group.add_argument(
        "--sprint",
        type=int,
        help="Sprint number",
    )

    group.add_argument(
        "--all",
        action="store_true",
        help="Entire project",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Folder where the PNG is saved (default: charts)",
    )

    args = parser.parse_args()

    issues = load_issues()
    selected = select_issues(issues, args.sprint)

    if not selected:
        parser.error("No issues found for this selection.")

    if args.all:
        title = "Entire Project"
        filename = "gantt_all.png"
    else:
        title = f"Sprint {args.sprint}"
        filename = f"gantt_sprint{args.sprint}.png"

    generate_gantt(selected, title, filename, args.output_dir)


if __name__ == "__main__":
    main()
