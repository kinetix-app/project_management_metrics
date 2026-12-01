"""Generate today's charts of the active sprint in charts/<date>/."""

import os
import subprocess
import sys
from datetime import date, datetime, timedelta

from earned_value import OUTPUT_DIR, TIMEZONE, load_issues


def active_sprint(issues, day):
    for issue in issues:
        sprint = issue.get("sprint")
        if not sprint:
            continue
        start = date.fromisoformat(sprint["startDate"])
        if start <= day < start + timedelta(days=sprint["duration"]):
            return sprint["title"].removeprefix("Sprint ")
    return None


def main():
    today = datetime.now(TIMEZONE).date()
    sprint = active_sprint(load_issues(), today)

    if sprint is None:
        print(f"No active sprint on {today}: nothing to generate.")
        return

    output_dir = OUTPUT_DIR / today.isoformat()
    common = ["--sprint", sprint, "--output-dir", str(output_dir)]

    for command in (
        ["burnup.py", *common],
        ["burndown.py", *common],
        ["gantt.py", *common],
        ["earned_value.py", *common, "--date", today.isoformat()],
    ):
        subprocess.run(
            [sys.executable, *command],
            check=True,
            env={**os.environ, "MPLBACKEND": "Agg"},
        )


if __name__ == "__main__":
    main()
