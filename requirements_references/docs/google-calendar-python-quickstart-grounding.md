# Google Calendar Python Quickstart Grounding

This document is a faithful local grounding of:

- https://developers.google.com/workspace/calendar/api/quickstart/python#set-up-environment
- https://github.com/googleworkspace/python-samples/blob/main/calendar/quickstart/quickstart.py

Captured on: 2026-03-02  
Upstream quickstart page "Last updated": 2026-02-18 UTC

## Scope

This captures the official quickstart setup for:

- Required Google Cloud setup and permissions flow
- Required Python package install command
- Official sample code/snippet source

## Prerequisite

- A Google account with Google Calendar enabled.

## Set Up Environment (Google Cloud)

### 1) Enable the API

In Google Cloud Console, enable **Google Calendar API** for your project:

- https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com

### 2) Configure OAuth Consent Screen (Google Auth Platform)

If this is a new Cloud project:

1. Go to **Google Auth platform > Branding**:
   - https://console.cloud.google.com/auth/branding
2. If prompted with "Google Auth platform not configured yet", click **Get Started**.
3. Under **App Information**:
   - Set **App name**
   - Set **User support email**
4. Under **Audience**:
   - Select **Internal** (quickstart default guidance)
5. Under **Contact Information**:
   - Enter notification **Email address**
6. Under **Finish**:
   - Review Google API Services User Data Policy
   - Accept policy checkbox
7. Click **Continue**, then **Create**.
8. For this quickstart, adding scopes can be skipped at this stage.

Reference pages linked by Google:

- https://console.cloud.google.com/auth/branding
- https://console.cloud.google.com/auth/audience
- https://console.cloud.google.com/auth/scopes

### 3) Authorize Credentials For Desktop App

To create OAuth client credentials for local Python quickstart:

1. Go to **Google Auth platform > Clients**:
   - https://console.cloud.google.com/auth/clients
2. Click **Create Client**.
3. Choose **Application type** = **Desktop app**.
4. Provide a credential name.
5. Click **Create**.
6. Download the OAuth client JSON and save it as `credentials.json` in your working directory.

## Python Packages (Official Command)

Google quickstart package install command:

```bash
python3 -m pip install --upgrade google-api-python-client google-auth-httplib2 google-auth-oauthlib
```

Repository alignment:

- [`requirements.txt`](/Users/blake/Projects/Sunset/GoogleCalendar/requirements.txt) already contains:
  - `google-api-python-client`
  - `google-auth-httplib2`
  - `google-auth-oauthlib`

## Python Snippet Capture

The official quickstart snippet is captured verbatim in:

- [`snippets/google_calendar_quickstart.py`](/Users/blake/Projects/Sunset/GoogleCalendar/snippets/google_calendar_quickstart.py)

Key behavior from snippet:

- Uses scope `https://www.googleapis.com/auth/calendar.readonly`
- Reads OAuth client config from `credentials.json`
- Caches user token in `token.json`
- Prints next 10 events from primary calendar

Run command:

```bash
python3 quickstart.py
```

## Expected Local Files

- `credentials.json`: downloaded Desktop OAuth client credentials
- `token.json`: generated after first OAuth browser consent

