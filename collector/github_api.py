"""Kleiner GitHub-REST-API-Client ohne externe Abhängigkeiten."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


API_ROOT = "https://api.github.com"
API_VERSION = "2022-11-28"


class GitHubAPIError(RuntimeError):
    pass


class GitHubAPI:
    def __init__(self, token: str | None = None):
        self.token = token or os.environ.get("GH_STATS_TOKEN", "")
        if not self.token:
            raise GitHubAPIError("GH_STATS_TOKEN fehlt. Token als Umgebungsvariable/Actions-Secret setzen.")

    def get(self, endpoint: str):
        url = endpoint if endpoint.startswith("https://") else API_ROOT + endpoint
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": API_VERSION,
                "User-Agent": "Schuberte60-GitHub-Statistics/1.0",
            },
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=40) as response:
                    payload = response.read().decode("utf-8")
                    return json.loads(payload) if payload else None
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code in (403, 429) and attempt < 3:
                    retry = exc.headers.get("Retry-After")
                    wait = int(retry) if retry and retry.isdigit() else 2 ** (attempt + 2)
                    time.sleep(min(wait, 60))
                    continue
                raise GitHubAPIError(f"GitHub API {exc.code} für {url}: {body[:500]}") from exc
            except urllib.error.URLError as exc:
                if attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                raise GitHubAPIError(f"Netzwerkfehler für {url}: {exc}") from exc
        raise GitHubAPIError(f"Anfrage fehlgeschlagen: {url}")

    def paginated(self, endpoint: str):
        page = 1
        results = []
        while True:
            separator = "&" if "?" in endpoint else "?"
            batch = self.get(f"{endpoint}{separator}per_page=100&page={page}")
            if not isinstance(batch, list):
                raise GitHubAPIError(f"Unerwartetes API-Ergebnis für {endpoint}")
            results.extend(batch)
            if len(batch) < 100:
                return results
            page += 1
