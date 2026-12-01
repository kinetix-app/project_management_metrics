
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ID = "PVT_kwDOFAa9Es4BlfeN"
OUTPUT = Path("issues_enriched.json")


def github_graphql(query, **variables):
    command = ["gh", "api", "graphql", "-f", f"query={query}"]

    for name, value in variables.items():
        command.extend(["-F", f"{name}={value}"])

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
    )

    response = json.loads(result.stdout)

    if response.get("errors"):
        raise RuntimeError(response["errors"])

    return response["data"]


def fetch_issue_fields(repository, issue_number):
    result = subprocess.run(
        [
            "gh", "api", "--paginate", "--slurp",
            "-H", "X-GitHub-Api-Version: 2026-03-10",
            f"repos/{repository}/issues/{issue_number}/issue-field-values",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return {
        field["issue_field_name"]: field.get("value")
        for page in json.loads(result.stdout)
        for field in page
    }


def fetch_issue_dates():
    query = """
    query($projectId: ID!, $cursor: String) {
      node(id: $projectId) {
        ... on ProjectV2 {
          items(first: 20, after: $cursor) {
            pageInfo {
              hasNextPage
              endCursor
            }
            nodes {
              id
              fieldValues(first: 30) {
                nodes {
                  ... on ProjectV2ItemFieldDateValue {
                    date
                    field {
                      ... on ProjectV2FieldCommon {
                        name
                      }
                    }
                  }
                }
              }
              content {
                ... on Issue {
                  number
                  title
                  createdAt
                  closedAt
                  state
                  stateReason
                  repository {
                    nameWithOwner
                  }
                  timelineItems(
                    first: 100
                    itemTypes: [PROJECT_V2_ITEM_STATUS_CHANGED_EVENT]
                  ) {
                    pageInfo {
                      hasNextPage
                    }
                    nodes {
                      ... on ProjectV2ItemStatusChangedEvent {
                        createdAt
                        previousStatus
                        status
                        project {
                          number
                        }
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
    """

    results = {}
    cursor = None

    while True:
        variables = {"projectId": PROJECT_ID}

        if cursor:
            variables["cursor"] = cursor

        data = github_graphql(query, **variables)
        page = data["node"]["items"]

        for item in page["nodes"]:
            issue = item["content"]

            if not issue:
                continue

            fields = {}

            for value in item["fieldValues"]["nodes"]:
                if value and value.get("date"):
                    fields[value["field"]["name"]] = value["date"]

            events = issue["timelineItems"]["nodes"]

            in_progress = sorted(
                event["createdAt"]
                for event in events
                if event
                and event.get("project")
                and event["project"]["number"] == 7
                and event.get("status") == "In progress"
            )

            results[item["id"]] = {
                **issue,
                "plannedStart": fields.get("Start date"),
                "plannedEnd": fields.get("Target date"),
                "actualStart": (
                    in_progress[0] if in_progress else None
                ),
                "actualEnd": issue["closedAt"],
                "statusHistoryComplete": (
                    not issue["timelineItems"]["pageInfo"]["hasNextPage"]
                ),
            }

        print(f"Elementos procesados: {len(results)}")

        if not page["pageInfo"]["hasNextPage"]:
            break

        cursor = page["pageInfo"]["endCursor"]

    return results


def main():
    # Actualizar los campos del proyecto
    result = subprocess.run(
        [
            "gh", "project", "item-list", "7",
            "--owner", "kinetix-app",
            "--limit", "500",
            "--format", "json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    project_data = json.loads(result.stdout)
    Path("issues.json").write_text(
        json.dumps(project_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    items = project_data["items"]

    dates = fetch_issue_dates()

    for item in items:
        issue = dates.get(item["id"])

        if issue:
            item["createdAt"] = issue["createdAt"]
            item["closedAt"] = issue["closedAt"]
            item["state"] = issue["state"]
            item["stateReason"] = issue["stateReason"]
            item["issueNumber"] = issue["number"]
            item["repositoryName"] = issue["repository"]["nameWithOwner"]
            item["actualStart"] = issue["actualStart"]
            item["actualEnd"] = issue["actualEnd"]
            item["statusHistoryComplete"] = issue["statusHistoryComplete"]
            fields = fetch_issue_fields(
                item["repositoryName"], item["issueNumber"],
            )
            item["plannedStart"] = fields.get("Start date")
            item["plannedEnd"] = fields.get("Target date")
            item["expectedHours"] = fields.get("Expected hours")
            item["spentHours"] = fields.get("Spent Hours")
            print(f"Procesada: {item['repositoryName']}#{item['issueNumber']}")

    OUTPUT.write_text(
        json.dumps(items, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nArchivo generado: {OUTPUT}")
    print(f"Elementos guardados: {len(items)}")
    print(f"Con fechas de issue: {sum('createdAt' in i for i in items)}")
    for field in (
        "plannedStart", "plannedEnd", "actualStart", "actualEnd",
        "expectedHours", "spentHours",
    ):
        count = sum(item.get(field) is not None for item in items)
        print(f"{field}: {count}/{len(items)}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        # Sin esto, el log de la Action no muestra el motivo del fallo de gh
        print(error.stderr, file=sys.stderr)
        raise
