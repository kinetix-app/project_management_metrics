````
# Kinetix — Project Management Metrics

Python scripts to automatically generate project management charts from GitHub Issues and GitHub Projects data.

The goal is to monitor the progress of the Kinetix project, track sprint execution, and visualize task completion throughout the development process.

## Features

The project generates three types of charts:

- **Burnup Chart:** Shows the evolution of the total scope and completed issues over time.
- **Burndown Chart:** Shows the number of remaining issues compared to the ideal completion rate.
- **Gantt Chart:** Visualizes issue timelines, including planned dates (when available) and actual creation/closure dates.

All charts can be generated for a specific sprint or for the entire project.

## Requirements

- Python 3
- GitHub CLI (`gh`)
- Matplotlib
- Access to the Kinetix GitHub organization and its SCRUM project

Install the required Python dependency:

```bash
python3 -m pip install matplotlib
````

Make sure GitHub CLI is installed and authenticated:

```
gh auth login
```

Grant access to GitHub Projects if necessary:

```
gh auth refresh -s read:project
```

## Project Structure

```
project_management_metrics/
├── fetch_issues.py
├── burnup.py
├── burndown.py
├── gantt.py
├── issues.json
├── issues_enriched.json
└── charts/
    ├── burnup_sprint1.png
    ├── burnup_sprint2.png
    ├── burnup_all.png
    ├── burndown_sprint1.png
    ├── burndown_sprint2.png
    ├── burndown_all.png
    ├── gantt_sprint1.png
    ├── gantt_sprint2.png
    └── gantt_all.png
```

The `charts/` directory is created automatically when generating the charts.

## 1. Fetch GitHub Issues

Before generating any charts, update the local dataset:

```
python3 fetch_issues.py
```

This script retrieves the latest information from the Kinetix GitHub Projects SCRUM board:

[https://github.com/orgs/kinetix-app/projects/7](https://github.com/orgs/kinetix-app/projects/7?utm_source=chatgpt.com)

It combines GitHub Projects data with additional information obtained through the GitHub GraphQL API.

The script automatically generates or updates two files:

- `issues.json`: Raw GitHub Projects data, including sprint assignments, statuses, assignees, and available custom fields.
- `issues_enriched.json`: Enriched dataset containing issue creation dates, closure dates, GitHub issue states, issue numbers, and repository information.

GitHub GraphQL pagination is handled automatically, allowing the script to retrieve more than 100 project items.

Important: Run this command whenever you want to update the charts with the latest GitHub data.

## 2. Generate Burnup Charts

Burnup charts visualize project progress using two lines:

- Total scope: Number of issues included in the scope over time.
- Completed: Number of issues completed over time.

Generate a Burnup Chart for a specific sprint:

```
python3 burnup.py --sprint 1
python3 burnup.py --sprint 2
python3 burnup.py --sprint 3
```

Generate a Burnup Chart for the entire project:

```
python3 burnup.py --all
```

The generated images are saved in `charts/`:

```
charts/burnup_sprint1.png
charts/burnup_sprint2.png
charts/burnup_all.png
```

## 3. Generate Burndown Charts

Burndown charts show how much work remains throughout a sprint or project.

They include:

- Remaining issues: Number of issues that have not been completed.
- Ideal remaining: Theoretical linear progression towards zero remaining issues.

Generate a Burndown Chart for a specific sprint:

```
python3 burndown.py --sprint 1
python3 burndown.py --sprint 2
python3 burndown.py --sprint 3
```

Generate a Burndown Chart for the entire project:

```
python3 burndown.py --all
```

The generated images are saved in `charts/`:

```
charts/burndown_sprint1.png
charts/burndown_sprint2.png
charts/burndown_all.png
```

## 4. Generate Gantt Charts

Gantt charts visualize the timeline of individual GitHub Issues.

Each task is represented by a horizontal bar indicating its duration.

The chart distinguishes between:

- Planned timeline: Start and target dates defined in GitHub Projects, when available.
- Observed timeline: Time between issue creation and closure, or the current date for open issues.

Generate a Gantt Chart for a specific sprint:

```
python3 gantt.py --sprint 1
python3 gantt.py --sprint 2
python3 gantt.py --sprint 3
```

Generate a Gantt Chart for the entire project:

```
python3 gantt.py --all
```

The generated images are saved in `charts/`:

```
charts/gantt_sprint1.png
charts/gantt_sprint2.png
charts/gantt_all.png
```

## 5. Complete Workflow

To update all project management metrics, first refresh the GitHub data:

```
python3 fetch_issues.py
```

Then generate the charts for the desired sprint.

For example, for Sprint 2:

```
python3 burnup.py --sprint 2
python3 burndown.py --sprint 2
python3 gantt.py --sprint 2
```

Alternatively, generate the charts for the entire project:

```
python3 burnup.py --all
python3 burndown.py --all
python3 gantt.py --all
```

All charts are exported automatically as PNG images with a resolution of 200 DPI, making them suitable for sprint reviews, reports, and presentations.

## Daily Metrics

The `Daily metrics` GitHub Action runs every day at 21:30 UTC (it can also be started manually from the Actions tab). It fetches the latest data, generates the charts of the sprint that is active that day and commits them to a folder named after the sample date:

```
charts/2026-12-01/
├── burnup_sprint3.png
├── burndown_sprint3.png
├── gantt_sprint3.png
├── indicators_sprint3.png
├── earned_value_sprint3.png
├── hours_sprint3.png
└── metrics.json
```

`metrics.json` stores the values of that day. The evolution charts (`earned_value` and `hours`) read the ones from previous days, so do not delete them.

The Action needs a repository secret named `METRICS_TOKEN`: a classic personal access token with the `repo`, `read:org` and `read:project` scopes.

### Cost and Earned Value

```
python3 earned_value.py --sprint 3
```

All values are hours × 22 €/h, and refer only to the sprint:

| Value | Calculation |
| ----- | ----------- |
| BAC | Sum of `Expected hours` of the sprint issues |
| PV  | `Expected hours` of the issues whose `Target date` has been reached |
| EV  | `Expected hours` of the closed issues |
| AC  | Sum of `Spent Hours`, including open issues |
| CPI, SPI | EV / AC, EV / PV |
| EAC, ETC, VAC | BAC / CPI, EAC − AC, BAC − EAC |

- Issues without `Expected hours` use the mean of the sprint and are listed as warnings. Issues without `Target date` are planned for the last day.
- Issues closed as not planned or duplicate are excluded from PV, EV and BAC, but their `Spent Hours` still count as cost.
- Issues without sprint that are closed during the sprint are included.
- `Spent Hours` has no history in GitHub, so the AC curve only exists from the first day the Action runs.

The indicators table also has a **Cumulative** column for the whole project: the PV, EV and AC of the previous sprints, as presented in the Sprint 2 review (`PREVIOUS_SPRINTS` in `earned_value.py`), plus those of the current sprint, measured against the Sprint 0 budget (`PROJECT_BAC`, €9,000).

## 6. Data Sources and Limitations

The metrics are calculated using data obtained from GitHub Projects and GitHub Issues.

The main data fields are:

| Field       | Description                                |
| ----------- | ------------------------------------------ |
| Sprint      | Sprint currently assigned to an issue      |
| Status      | Current GitHub Projects workflow status    |
| Assignees   | Team members responsible for an issue      |
| CreatedAt   | Date when the GitHub Issue was created     |
| ClosedAt    | Date when the GitHub Issue was last closed |
| State       | Current GitHub Issue state                 |
| Start date  | Planned start date, when available         |
| Target date | Planned completion date, when available    |

### Historical Data Limitations

The current implementation uses the latest available sprint assignments.

Consequently, issues moved between sprints may affect historical calculations.

Additionally:

- GitHub Issue closure dates are used to determine task completion.
- The GitHub Projects `Done` status does not necessarily mean that an issue has been closed.
- Burnup scope is approximated using issue creation dates rather than the historical dates when issues entered a sprint.
- Burndown charts use the current known sprint scope as their initial reference.
- Gantt charts use issue creation dates as an approximation of actual start dates.
- Planned Gantt timelines are only displayed when both start and target dates are available.
- The scripts currently measure progress by issue count, not story points or estimated effort.
- Draft items without associated GitHub Issues are excluded from date-based charts.

These limitations should be considered when interpreting historical sprint performance.

## 7. GitHub Project Configuration

The scripts are configured for:

- Organization: `kinetix-app`
- Project: `SCRUM`
- Project Number: `7`
- Project Type: GitHub Projects v2

Project URL:

[https://github.com/orgs/kinetix-app/projects/7](https://github.com/orgs/kinetix-app/projects/7?utm_source=chatgpt.com)

Sprint information is obtained from the GitHub Projects iteration field.

The scripts automatically use the available sprint start dates and durations, so no manual date configuration is required when generating sprint charts.

## 8. Future Improvements

Potential improvements include:

- Reconstructing historical sprint assignments.
- Tracking changes in sprint scope over time.
- Generating metrics based on story points or estimated effort.
- Comparing planned effort against actual effort.
- Adding velocity charts for sprint performance.
- Creating automated project management reports.
- Generating all charts through a single command.
- Integrating the charts into a project management dashboard.

## Technologies

- Python 3: Data processing and chart generation.
- GitHub CLI: GitHub authentication and API access.
- GitHub GraphQL API: Retrieval of GitHub Issues and Projects information.
- Matplotlib: Data visualization and PNG export.
- JSON: Local storage of project management data.

Developed for Kinetix, as part of the project's Scrum-based development and project management process.

```
```