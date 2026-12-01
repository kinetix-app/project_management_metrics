
import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates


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
        return [
            issue
            for issue in json.load(f)
            if issue.get("createdAt")
        ]


def select_issues(issues, sprint_number=None):
    if sprint_number is None:
        return issues

    sprint_name = f"Sprint {sprint_number}"

    return [
        issue
        for issue in issues
        if (issue.get("sprint") or {}).get("title") == sprint_name
    ]


def get_date_range(issues, sprint_number):
    if sprint_number is None:
        start = min(parse_date(i["createdAt"]) for i in issues)
        end = date.today()
        return start, end

    sprint_data = next(
        (
            issue["sprint"]
            for issue in issues
            if issue.get("sprint")
        ),
        None,
    )

    if not sprint_data:
        raise ValueError("No sprint dates found.")

    start = date.fromisoformat(sprint_data["startDate"])
    duration = sprint_data["duration"]
    end = start + timedelta(days=duration - 1)

    return start, end


def generate_burnup(issues, start, end, title, filename, output_dir=OUTPUT_DIR):
    if not issues:
        raise ValueError("No issues found for this selection.")

    days = [
        start + timedelta(days=i)
        for i in range((end - start).days + 1)
    ]

    scope = []
    completed = []

    for day in days:
        scope.append(
            sum(
                parse_date(issue["createdAt"]) <= day
                for issue in issues
            )
        )

        completed.append(
            sum(
                parse_date(issue["createdAt"]) <= day
                and issue.get("closedAt") is not None
                and parse_date(issue["closedAt"]) <= day
                for issue in issues
            )
        )

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.step(
        days,
        scope,
        where="post",
        linewidth=2,
        label="Total scope",
    )

    ax.step(
        days,
        completed,
        where="post",
        linewidth=2,
        label="Completed",
    )

    ax.set_title(f"{title} — Burnup Chart")
    ax.set_xlabel("Date")
    ax.set_ylabel("Number of issues")
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.25)
    ax.legend()

    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %Y"))

    fig.autofmt_xdate()
    fig.tight_layout()

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename
    fig.savefig(output_path, dpi=200)
    plt.show()
    plt.close(fig)

    print(f"\nChart generated: {output_path}")
    print(f"Issues in selection: {len(issues)}")
    print(f"Scope at end: {scope[-1]}")
    print(f"Completed at end: {completed[-1]}")
    print(f"Remaining at end: {scope[-1] - completed[-1]}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate a GitHub Projects Burnup Chart"
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--sprint",
        type=int,
        help="Sprint number (e.g. 1, 2, 3)",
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

    all_issues = load_issues()

    selected = select_issues(
        all_issues,
        sprint_number=args.sprint,
    )

    if not selected:
        parser.error("No issues found for the requested selection.")

    start, end = get_date_range(selected, args.sprint)

    if args.all:
        title = "Entire Project"
        filename = "burnup_all.png"
    else:
        title = f"Sprint {args.sprint}"
        filename = f"burnup_sprint{args.sprint}.png"

    generate_burnup(selected, start, end, title, filename, args.output_dir)


if __name__ == "__main__":
    main()
