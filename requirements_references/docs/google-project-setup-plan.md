# Google Project Setup Plan (GAM + Python Quickstart)

Date: 2026-03-02

## Local Binary Paths (This Machine)

- `gam`: `/Users/blake/.local/share/mise/installs/gam/7.34.03/gam`
- `python`: `/Users/blake/.local/share/mise/installs/python/3.12.10/bin/python`
- `pwsh`: `/Users/blake/.local/share/mise/installs/powershell/7.5.3/pwsh`

## Goal

Create a repeatable setup flow for a Google Cloud project that supports:

- GAM-based project/bootstrap management
- Google Calendar Python quickstart permission checks (`calendar.readonly`)

## Inputs (Faithful Sources Saved In Repo)

Google Calendar quickstart references:

- [`references/google-calendar/INDEX.md`](/Users/blake/Projects/Sunset/GoogleCalendar/references/google-calendar/INDEX.md)
- [`references/google-calendar/python-quickstart-set-up-environment.html`](/Users/blake/Projects/Sunset/GoogleCalendar/references/google-calendar/python-quickstart-set-up-environment.html)
- [`references/google-calendar/quickstart.py`](/Users/blake/Projects/Sunset/GoogleCalendar/references/google-calendar/quickstart.py)

GAM references:

- [`references/gam/INDEX.md`](/Users/blake/Projects/Sunset/GoogleCalendar/references/gam/INDEX.md)
- [`references/gam/wiki/Authorization.md`](/Users/blake/Projects/Sunset/GoogleCalendar/references/gam/wiki/Authorization.md)
- [`references/gam/wiki/How-to-Install-GAM7.md`](/Users/blake/Projects/Sunset/GoogleCalendar/references/gam/wiki/How-to-Install-GAM7.md)
- [`references/gam/local/GamCommands-7.34.03.txt`](/Users/blake/Projects/Sunset/GoogleCalendar/references/gam/local/GamCommands-7.34.03.txt)

## Implementation Plan

1. Bootstrap project with GAM.
   - Command path: `create`, `use`, or `update`.
   - Script: [`Invoke-Setup.ps1`](/Users/blake/Projects/Sunset/GoogleCalendar/Invoke-Setup.ps1)
2. Ensure Python dependencies are installed.
   - Uses `requirements.txt`.
3. Complete manual OAuth Desktop client step in Cloud Console.
   - Save downloaded file as `credentials.json` in repo root.
4. Run permission test script.
   - Script: [`test.py`](/Users/blake/Projects/Sunset/GoogleCalendar/test.py)
   - Confirms auth + Calendar API read access.

## Script Flow

### Setup Script

`Invoke-Setup.ps1` supports:

- `-ProjectAction create|use|update|none`
- `-AdminEmail <email>`
- `-ProjectId <project-id>`
- `-SkipPythonInstall`
- `-SkipGam`
- `-RunTest`
- `-SetMiseEnv:$true|$false` (default: `$true`)
- `-MiseEnvFile <path>` (default: `.mise.local.toml`)
- `-MiseAgeEncrypt` (optional, requires mise age setup)

Examples:

```powershell
# Create a new project and prepare environment
./Invoke-Setup.ps1 -ProjectAction create -AdminEmail admin@domain.com -ProjectId my-calendar-project

# Use an existing project
./Invoke-Setup.ps1 -ProjectAction use -AdminEmail admin@domain.com -ProjectId existing-project-id

# Only run dependency install + test after credentials.json is available
./Invoke-Setup.ps1 -ProjectAction none -SkipGam -RunTest
```

By default, setup writes local environment values with `mise set --file .mise.local.toml`, including:

- `GOOGLE_CREDENTIALS_FILE`
- `GOOGLE_TOKEN_FILE`
- `GOOGLE_CALENDAR_SCOPES`
- `GOOGLE_CALENDAR_ID`
- `GOOGLE_CALENDAR_MAX_RESULTS`
- `GOOGLE_PROJECT_ID` (from GAM)
- `GOOGLE_ADMIN_EMAIL` (from GAM/gam.cfg)
- `GOOGLE_WORKSPACE_DOMAIN` (from GAM)
- `GOOGLE_WORKSPACE_CUSTOMER_ID` (from GAM)

### Permission Test

`test.py` performs:

- OAuth login/token cache (`credentials.json` -> `token.json`)
- Calendar list read
- Primary calendar event read

Run:

```bash
python test.py
```

Optional env vars:

- `GOOGLE_CALENDAR_SCOPES` (comma-separated scopes)
- `GOOGLE_CREDENTIALS_FILE` (default `credentials.json`)
- `GOOGLE_TOKEN_FILE` (default `token.json`)
- `GOOGLE_CALENDAR_ID` (default `primary`)
- `GOOGLE_CALENDAR_MAX_RESULTS` (default `1`)
- `GOOGLE_PROJECT_ID`
- `GOOGLE_WORKSPACE_DOMAIN`

## Known Boundary

GAM can automate project/bootstrap and many API setup tasks, but Python quickstart still needs a Desktop OAuth client JSON (`credentials.json`) available in this repo for local OAuth login flow.
