# GitHub-Statistics v1.0

Zentrales Dashboard für GitHub-Kennzahlen des Kontos `Schuberte60`.

## Funktionen

- Ermittelt eigene Repositories (standardmäßig öffentlich; private Repositories optional).
- Archiviert täglich Views und Clones. GitHub liefert dafür jeweils nur die letzten 14 Tage.
- Archiviert Release-Downloadzähler je Release-Datei.
- Erfasst Stars, Forks und Repository-Metadaten als tägliche Snapshots.
- Erstellt ein interaktives HTML-Dashboard mit Projektvergleich und Zeitverläufen.
- CSV- und JSON-Datenexport.
- Automatischer Lauf über GitHub Actions und Veröffentlichung über GitHub Pages.

## Wichtige Einschränkungen

1. **Views und Clones:** GitHub stellt über die Traffic-API nur die letzten 14 Tage bereit. Die tägliche Archivierung muss daher aktiviert bleiben. Bereits vor dem ersten Lauf vergangene Zeiträume lassen sich nicht nachträglich rekonstruieren.
2. **Clones sind keine eindeutigen Personen:** GitHub zählt Git-Zugriffe/Clones, nicht tatsächliche Installationen oder Programmstarts.
3. **Release-Downloads:** Gezählt werden Downloads der Release-Assets. ZIP-/TAR-Quellcodearchive, die GitHub automatisch für Tags anbietet, sind keine normalen Release-Assets und werden hier nicht als Asset-Download gezählt.
4. **Stars/Forks:** Die täglichen Snapshots erlauben eine Verlaufskurve ab dem ersten Lauf, nicht rückwirkend.
5. Traffic-Zugriff erfordert Schreibzugriff auf das jeweilige Repository. Für Fine-grained PATs ist `Administration: Read-only` erforderlich.

## Installation im bereits angelegten Repository

1. Entpacke dieses ZIP.
2. Lade den **Inhalt** des Ordners `GitHub-Statistics-v1.0` in das Repository `Schuberte60/GitHub-Statistics` hoch.
3. Committe auf den Standardbranch (normalerweise `main`).
4. Lege das Secret `GH_STATS_TOKEN` an:
   - Repository → Settings → Secrets and variables → Actions → New repository secret.
   - Name: `GH_STATS_TOKEN`.
   - Wert: dein Fine-grained Personal Access Token.
5. Erstelle das Token unter GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens.
   - Resource owner: `Schuberte60`
   - Repository access: **All repositories** (wenn alle eigenen Repositories erfasst werden sollen; alternativ nur ausgewählte Repositories)
   - Repository permissions:
     - Administration: Read-only
     - Contents: Read-only
     - Metadata: Read-only (wird automatisch benötigt)
   - Keine Schreibrechte für das PAT vergeben.
6. Unter Settings → Actions → General prüfen, dass GitHub Actions Schreibzugriff auf den Repository-Inhalt haben darf (Workflow-Berechtigung `contents: write` wird explizit gesetzt).
7. Unter Settings → Pages:
   - Source: **GitHub Actions**.
8. Unter Actions den Workflow **GitHub Statistics** einmal manuell über „Run workflow“ starten.

## Konfiguration

`config.json`:

```json
{
  "owner": "Schuberte60",
  "include_private": false,
  "exclude_repositories": ["GitHub-Statistics"],
  "dashboard_title": "Schuberte60 – GitHub Statistics",
  "timezone": "Europe/Vienna"
}
```

- `include_private: false`: nur öffentliche eigene Repositories.
- `include_private: true`: zusätzlich private eigene Repositories, sofern das PAT Zugriff darauf hat.
- `exclude_repositories`: Repository-Namen, die nicht in die Auswertung einfließen sollen. Das Statistik-Repository selbst ist standardmäßig ausgeschlossen.

## Lokaler Test (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:GH_STATS_TOKEN = "DEIN_TOKEN"
$env:GITHUB_REPOSITORY = "Schuberte60/GitHub-Statistics"
python -m collector.collect
```

Das Token wird nicht in Dateien geschrieben. Nach dem Test kann die Umgebungsvariable geschlossen werden, indem das Terminal beendet wird.

## Datenstruktur

- `data/repositories.json`: letzter Repository-Snapshot.
- `data/traffic.jsonl`: tägliche Traffic-Snapshots (je Repository).
- `data/releases.jsonl`: tägliche Release-Asset-Zähler.
- `data/repository_metrics.jsonl`: Stars/Forks/Metadaten-Snapshots.
- `data/dashboard.json`: Datensatz für das Dashboard.
- `exports/*.csv`: Tabellenexporte.

JSONL bedeutet: eine JSON-Aufzeichnung pro Zeile. So können Daten tageweise angehängt werden.

## Dashboard

Nach Aktivierung von GitHub Pages:
`https://schuberte60.github.io/GitHub-Statistics/`

Die Veröffentlichung erfolgt nach jedem erfolgreichen Sammellauf über den zweiten Workflow-Schritt.

## Fehlerbehebung

- **403 bei Traffic:** Prüfe, ob das PAT `Administration: Read-only` besitzt und ob dein Konto Schreibzugriff auf das Repository hat.
- **404/403 bei privaten Repositories:** Prüfe `include_private`, Repository-Auswahl des PAT und Berechtigungen.
- **Leere Downloadliste:** Es gibt möglicherweise noch keine veröffentlichten Releases mit hochgeladenen Assets.
- **Erster Lauf:** Es gibt noch keine Historie. Diese entsteht ab dem ersten erfolgreichen Lauf.
