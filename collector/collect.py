"""Sammelt Repository-, Traffic- und Release-Kennzahlen und aktualisiert JSONL/CSV."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from collector.github_api import GitHubAPI, GitHubAPIError


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXPORTS = ROOT / "exports"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def now_values():
    tz = ZoneInfo(CONFIG.get("timezone", "Europe/Vienna"))
    local_now = datetime.now(tz)
    return local_now.date().isoformat(), datetime.now(timezone.utc).isoformat()


def append_jsonl(path: Path, record: dict):
    path.parent.mkdir(parents=True, exist_ok=True)

    # Datum, Repository und Messart unterscheiden Views und Clones.
    # Release-Assets werden zusätzlich über Release-ID und Asset-ID identifiziert.
    key_fields = ("date", "repository", "metric", "release_id", "asset_id")
    key = tuple(record.get(k) for k in key_fields)

    old = []

    if path.exists():
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    item = json.loads(line)
                    item_key = tuple(item.get(k) for k in key_fields)

                    if item_key != key:
                        old.append(item)

                except json.JSONDecodeError:
                    continue

    old.append(record)

    with path.open("w", encoding="utf-8") as handle:
        for item in old:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def export_jsonl_to_csv(source: Path, target: Path):
    records = []

    if source.exists():
        for line in source.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    if not records:
        return

    keys = sorted({key for row in records for key in row})
    target.parent.mkdir(parents=True, exist_ok=True)

    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=keys,
            extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(records)


def main():
    DATA.mkdir(exist_ok=True)
    EXPORTS.mkdir(exist_ok=True)

    api = GitHubAPI()
    owner = CONFIG["owner"]
    date, collected_at = now_values()

    include_private = bool(CONFIG.get("include_private", False))
    excluded = set(CONFIG.get("exclude_repositories", []))

    visibility = "all" if include_private else "public"

    repos = api.paginated(
        f"/users/{owner}/repos?type={visibility}&sort=updated"
    )

    repos = [
        repo for repo in repos
        if repo.get("owner", {}).get("login", "").lower() == owner.lower()
        and repo.get("name") not in excluded
        and not repo.get("fork", False)
    ]

    repository_snapshot = []

    for repo in repos:
        full_name = repo["full_name"]

        repository_snapshot.append({
            "date": date,
            "collected_at": collected_at,
            "name": repo["name"],
            "full_name": full_name,
            "html_url": repo["html_url"],
            "description": repo.get("description"),
            "private": repo.get("private", False),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
            "watchers": repo.get("watchers_count", 0),
            "open_issues": repo.get("open_issues_count", 0),
            "language": repo.get("language"),
            "created_at": repo.get("created_at"),
            "updated_at": repo.get("updated_at"),
            "default_branch": repo.get("default_branch"),
        })

        # Traffic API: rollierende 14-Tage-Werte und Tagesdaten.
        # Views und Clones werden als getrennte Datensätze gespeichert.
        for endpoint, metric in (
            ("views", "views"),
            ("clones", "clones")
        ):
            try:
                payload = api.get(
                    f"/repos/{full_name}/traffic/{endpoint}"
                )

                record = {
                    "date": date,
                    "collected_at": collected_at,
                    "repository": full_name,
                    "metric": metric,
                    "count_14d": payload.get("count", 0),
                    "uniques_14d": payload.get("uniques", 0),
                    "daily": payload.get(metric, []),
                    "status": "ok",
                }

            except GitHubAPIError as exc:
                print(f"WARN Traffic {metric} {full_name}: {exc}")

                record = {
                    "date": date,
                    "collected_at": collected_at,
                    "repository": full_name,
                    "metric": metric,
                    "count_14d": None,
                    "uniques_14d": None,
                    "daily": [],
                    "status": "unavailable",
                    "error": str(exc)[:300],
                }

            append_jsonl(DATA / "traffic.jsonl", record)

        # Release-Assets:
        # Der aktuelle kumulierte Download-Zähler wird täglich gespeichert.
        try:
            releases = api.paginated(
                f"/repos/{full_name}/releases"
            )

            for release in releases:
                for asset in release.get("assets", []):
                    append_jsonl(
                        DATA / "releases.jsonl",
                        {
                            "date": date,
                            "collected_at": collected_at,
                            "repository": full_name,
                            "release_id": release["id"],
                            "tag_name": release.get("tag_name"),
                            "release_name": release.get("name"),
                            "published_at": release.get("published_at"),
                            "asset_id": asset["id"],
                            "asset_name": asset["name"],
                            "download_count": asset.get(
                                "download_count", 0
                            ),
                            "browser_download_url": asset.get(
                                "browser_download_url"
                            ),
                        }
                    )

        except GitHubAPIError as exc:
            print(f"WARN Releases {full_name}: {exc}")

        # Repository-Kennzahlen.
        append_jsonl(
            DATA / "repository_metrics.jsonl",
            {
                "date": date,
                "collected_at": collected_at,
                "repository": full_name,
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "watchers": repo.get("watchers_count", 0),
                "open_issues": repo.get("open_issues_count", 0),
            }
        )

    # Aktueller Repository-Snapshot.
    write_json(
        DATA / "repositories.json",
        repository_snapshot
    )

    # Dashboard-Daten aktualisieren.
    build_dashboard_data(repository_snapshot)

    # CSV-Exporte aktualisieren.
    export_jsonl_to_csv(
        DATA / "traffic.jsonl",
        EXPORTS / "traffic.csv"
    )

    export_jsonl_to_csv(
        DATA / "releases.jsonl",
        EXPORTS / "releases.csv"
    )

    export_jsonl_to_csv(
        DATA / "repository_metrics.jsonl",
        EXPORTS / "repository_metrics.csv"
    )

    print(
        f"Fertig: {len(repository_snapshot)} Repositories erfasst."
    )


def build_dashboard_data(repositories):
    def read_jsonl(path):
        if not path.exists():
            return []

        rows = []

        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue

        return rows

    dashboard = {
        "owner": CONFIG["owner"],
        "title": CONFIG.get(
            "dashboard_title",
            "GitHub Statistics"
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repositories": repositories,
        "traffic": read_jsonl(DATA / "traffic.jsonl"),
        "releases": read_jsonl(DATA / "releases.jsonl"),
        "repository_metrics": read_jsonl(
            DATA / "repository_metrics.jsonl"
        ),
    }

    write_json(
        DATA / "dashboard.json",
        dashboard
    )


if __name__ == "__main__":
    main()
