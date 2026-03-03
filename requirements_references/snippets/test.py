#!/usr/bin/env python3
"""Basic Google Calendar API permission test for this repo."""

import datetime
import os
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

DEFAULT_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
SCOPES = [s.strip() for s in os.getenv("GOOGLE_CALENDAR_SCOPES", DEFAULT_SCOPE).split(",") if s.strip()]
TOKEN_FILE = os.getenv("GOOGLE_TOKEN_FILE", "token.json")
CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary")
PROJECT_ID = os.getenv("GOOGLE_PROJECT_ID", "")
WORKSPACE_DOMAIN = os.getenv("GOOGLE_WORKSPACE_DOMAIN", "")


def get_max_results() -> int:
    raw = os.getenv("GOOGLE_CALENDAR_MAX_RESULTS", "1").strip()
    try:
        value = int(raw)
        return max(1, value)
    except ValueError:
        return 1


def get_credentials() -> Credentials:
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"Missing {CREDENTIALS_FILE}. Download a Desktop OAuth client JSON and place it in repo root."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w", encoding="utf-8") as token_file:
            token_file.write(creds.to_json())

    return creds


def main() -> int:
    try:
        creds = get_credentials()
        service = build("calendar", "v3", credentials=creds)

        print("Authenticated. Testing Calendar API access...")
        print(f"Scopes requested: {', '.join(SCOPES)}")
        if PROJECT_ID:
            print(f"Project ID: {PROJECT_ID}")
        if WORKSPACE_DOMAIN:
            print(f"Workspace domain: {WORKSPACE_DOMAIN}")

        calendars = service.calendarList().list(maxResults=10).execute().get("items", [])
        print(f"Calendar list access OK. Visible calendars: {len(calendars)}")

        now = datetime.datetime.now(tz=datetime.timezone.utc).isoformat()
        max_results = get_max_results()
        events = (
            service.events()
            .list(
                calendarId=CALENDAR_ID,
                timeMin=now,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
            .get("items", [])
        )

        print(f"Calendar read access OK for '{CALENDAR_ID}'.")
        if events:
            start = events[0]["start"].get("dateTime", events[0]["start"].get("date"))
            summary = events[0].get("summary", "<no summary>")
            print(f"Next event: {start} | {summary}")
        else:
            print("No upcoming events found.")
        return 0
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}")
        return 2
    except HttpError as exc:
        print(f"ERROR: Google API request failed: {exc}")
        if getattr(exc, "status_code", None) == 403:
            print("Likely permission/scope/API enablement issue. Verify Calendar API and OAuth scopes.")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Unexpected failure: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
