"""Minimal Textual workflow: load, select, review, confirm delete."""

from __future__ import annotations

import datetime
import importlib
import json
import os
import traceback
from dataclasses import dataclass
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal
from textual.widgets import (
    Button,
    ContentSwitcher,
    Footer,
    Header,
    LoadingIndicator,
    Log,
    ProgressBar,
    SelectionList,
    Static,
)
from textual.worker import Worker, WorkerState

WRITE_SCOPE = "https://www.googleapis.com/auth/calendar"
REPO_ROOT = Path(__file__).resolve().parents[1]
HARDCODED_CREDENTIALS_FILE = str(REPO_ROOT / "credentials.json")
HARDCODED_TOKEN_FILE = str(REPO_ROOT / "token.json")
WINDOW_DAYS = 90


@dataclass
class CalendarInfo:
    """Calendar row and optional computed event stats."""

    calendar_id: str
    summary: str
    primary: bool
    access_role: str
    last_90_days_count: int | None
    next_90_days_count: int | None
    next_event_date: str
    last_event_date: str
    stats_error: str | None = None


def _scopes() -> list[str]:
    return [WRITE_SCOPE]


def _credentials_file() -> str:
    return HARDCODED_CREDENTIALS_FILE


def _token_file() -> str:
    return HARDCODED_TOKEN_FILE


def _get_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    scopes = _scopes()
    token_file = _token_file()
    creds = None

    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, scopes)
        if creds and not creds.has_scopes([WRITE_SCOPE]):
            creds = None

    if not creds or not creds.valid:
        credentials_file = _credentials_file()
        if not os.path.exists(credentials_file):
            raise FileNotFoundError(
                f"Missing {credentials_file}. Add credentials.json in repo root."
            )

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as error:  # noqa: BLE001
                if "invalid_scope" not in str(error):
                    raise
                flow = InstalledAppFlow.from_client_secrets_file(credentials_file, scopes)
                creds = flow.run_local_server(port=0)
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, scopes)
            creds = flow.run_local_server(port=0)

        with open(token_file, "w", encoding="utf-8") as token_out:
            token_out.write(creds.to_json())

    return creds


def _calendar_service():
    from googleapiclient.discovery import build

    return build("calendar", "v3", credentials=_get_credentials(), cache_discovery=False)


class GoogleCalendarPruneApp(App[None]):
    """Simple prune flow app."""

    TITLE = "Google Calendar Prune"
    BINDINGS = [
        Binding("q", "quit", "Quit", show=True),
        Binding("ctrl+p", "command_palette", "Palette", show=True),
    ]
    CSS = """
    Screen { layout: vertical; }

    #preload, #review {
        height: 1fr;
        margin: 1 2;
        border: round $panel;
        padding: 1;
    }

    #preload-log, #review-log { height: 1fr; }
    #calendar-selection { height: 1fr; }
    #review-table { height: 1fr; }
    #calendar-list-panel {
        height: 1fr;
        border: round $panel;
        padding: 1;
        margin: 1 2 0 2;
    }
    #preload-progress, #delete-progress {
        width: 100%;
        margin-top: 1;
    }

    #select-actions, #review-actions {
        height: auto;
        margin-top: 1;
        margin-left: 2;
        margin-right: 2;
    }

    #preload-actions {
        height: auto;
        margin-top: 1;
    }

    #preload-actions Button, #select-actions Button, #review-actions Button {
        margin-right: 1;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self.calendars: dict[str, CalendarInfo] = {}
        self.review_ids: list[str] = []
        self.preload_output_lines: list[str] = []
        self.review_output_lines: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with ContentSwitcher(initial="preload", id="steps"):
            with Container(id="preload"):
                yield Static(id="preload-banner")
                yield Static("Step 1/4: Load calendars")
                with Horizontal():
                    yield LoadingIndicator(id="preload-indicator")
                    yield Static("Calendars loaded: 0/0", id="preload-count")
                yield ProgressBar(total=1, show_eta=False, id="preload-progress")
                yield Static("Status: idle", id="preload-status")
                with Horizontal(id="preload-actions"):
                    yield Button("Copy Output", id="copy-preload-output")
                yield Log(id="preload-log")

            with Container(id="select"):
                with Container(id="calendar-list-panel"):
                    yield SelectionList(id="calendar-selection")
                with Horizontal(id="select-actions"):
                    yield Button("Select All", id="select-all")
                    yield Button("Select None", id="select-none")
                    yield Button("Invert", id="select-invert")
                    yield Button("Select Empty", id="select-empty")
                    yield Button("Select Owned Calendars", id="select-owned")
                    yield Button("Review Selected", id="review-selected", variant="primary", disabled=True)
                    yield Button("Reload", id="reload")

            with Container(id="review"):
                yield Static("Step 3/4: Review")
                yield Static(id="review-table")
                yield ProgressBar(total=1, show_eta=False, id="delete-progress")
                yield Static("Delete progress: 0/0", id="delete-progress-text")
                yield Log(id="review-log")
                with Horizontal(id="review-actions"):
                    yield Button("Back to Calendar List", id="review-back")
                    yield Button("Copy Output", id="copy-review-output")
                    yield Button("Yes, Delete Permanently", id="confirm-delete", variant="error", disabled=True)

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#calendar-list-panel", Container).border_title = "Step 2/4: Select calendars to prune"
        self.query_one("#preload-banner", Static).update(self._build_preload_banner())
        self._set_review_table([])
        self._start_preload()

    def _show_step(self, step_id: str) -> None:
        self.query_one("#steps", ContentSwitcher).current = step_id

    def _write_preload_log(self, message: str) -> None:
        self.preload_output_lines.append(message)
        self.query_one("#preload-log", Log).write_line(message)

    def _write_review_log(self, message: str) -> None:
        self.review_output_lines.append(message)
        self.query_one("#review-log", Log).write_line(message)

    def _selected_ids(self) -> list[str]:
        return list(self.query_one("#calendar-selection", SelectionList).selected)

    def _set_preload_progress(self, done: int, total: int) -> None:
        self.query_one("#preload-count", Static).update(f"Calendars loaded: {done}/{total}")
        self.query_one("#preload-progress", ProgressBar).update(total=max(1, total), progress=done)

    def _set_preload_status(self, message: str) -> None:
        self.query_one("#preload-status", Static).update(f"Status: {message}")

    def _set_select_status(self, message: str) -> None:
        _ = message

    def _set_delete_status(self, message: str) -> None:
        self.query_one("#delete-progress-text", Static).update(message)

    def _update_review_progress(self, done: int, total: int) -> None:
        self.query_one("#delete-progress", ProgressBar).update(total=max(1, total), progress=done)
        self.query_one("#delete-progress-text", Static).update(f"Review progress: {done}/{total}")

    def _update_delete_progress(self, done: int, total: int) -> None:
        self.query_one("#delete-progress", ProgressBar).update(total=max(1, total), progress=done)
        self.query_one("#delete-progress-text", Static).update(f"Delete progress: {done}/{total}")

    def _build_preload_banner(self):
        from rich.align import Align
        from rich.text import Text

        title = "google_calendar_prune"
        try:
            from rich_pyfiglet import RichFiglet

            banner = RichFiglet(title, font="standard", colors=["cyan", "blue"])
            return Align.center(banner)
        except Exception:  # noqa: BLE001
            return Align.center(Text(title, style="bold cyan"))

    def _build_review_table(
        self,
        rows: list[tuple[str, str, str, str, str, str]],
    ):
        from rich.table import Table

        table = Table(expand=True, show_header=True, header_style="bold")
        table.add_column("calendar", overflow="fold")
        table.add_column("role", width=10)
        table.add_column("past", justify="right", width=8)
        table.add_column("future", justify="right", width=8)
        table.add_column("next", width=24)
        table.add_column("last", width=24)

        if not rows:
            table.add_row("-", "-", "-", "-", "-", "-")
            return table

        for row in rows:
            table.add_row(*row)
        return table

    def _set_review_table(self, rows: list[tuple[str, str, str, str, str, str]]) -> None:
        self.query_one("#review-table", Static).update(self._build_review_table(rows))

    def _copy_output_to_clipboard(self, lines: list[str], status_setter) -> None:
        payload = "\n".join(lines).strip()
        if not payload:
            status_setter("nothing to copy")
            return
        try:
            self.copy_to_clipboard(payload)
            status_setter("output copied to clipboard")
        except Exception as error:  # noqa: BLE001
            status_setter(f"copy failed: {error}")

    def _start_preload(self) -> None:
        self._show_step("preload")
        self.query_one("#preload-indicator", LoadingIndicator).display = True
        self.query_one("#preload-count", Static).update("Calendars loaded: 0/0")
        self.query_one("#preload-progress", ProgressBar).update(total=1, progress=0)
        self.query_one("#preload-status", Static).update("Status: starting")
        self.query_one("#preload-log", Log).clear()
        self.preload_output_lines = []
        self._write_preload_log("Starting calendar preload...")
        self.run_worker(
            self._worker_load_calendars,
            name="load-calendars",
            thread=True,
            exclusive=True,
            exit_on_error=False,
        )

    def _worker_load_calendars(self) -> list[CalendarInfo]:
        self.call_from_thread(self._set_preload_status, "authenticating")
        self.call_from_thread(self._write_preload_log, "Authenticating with Google Calendar API...")
        service = _calendar_service()
        self.call_from_thread(self._set_preload_status, "loading calendar list")
        self.call_from_thread(self._write_preload_log, "Authentication complete. Fetching calendar list...")

        items: list[dict] = []
        page_token = None
        while True:
            result = service.calendarList().list(maxResults=250, pageToken=page_token).execute()
            items.extend(result.get("items", []))
            page_token = result.get("nextPageToken")
            if not page_token:
                break

        total = len(items)
        self.call_from_thread(self._set_preload_progress, 0, total)
        self.call_from_thread(self._write_preload_log, f"Loaded {total} calendars.")
        self.call_from_thread(self._set_preload_status, f"building list 0/{total}")
        calendars: list[CalendarInfo] = []

        for index, item in enumerate(items, start=1):
            calendar_id = item["id"]
            summary = item.get("summaryOverride") or item.get("summary") or calendar_id
            primary = bool(item.get("primary", False))
            access_role = item.get("accessRole", "unknown")
            calendars.append(
                CalendarInfo(
                    calendar_id=calendar_id,
                    summary=summary,
                    primary=primary,
                    access_role=access_role,
                    last_90_days_count=None,
                    next_90_days_count=None,
                    next_event_date="-",
                    last_event_date="-",
                    stats_error=None,
                )
            )
            self.call_from_thread(self._set_preload_progress, index, total)
            self.call_from_thread(self._set_preload_status, f"building list {index}/{total}")

        calendars.sort(key=lambda c: (not c.primary, c.access_role.lower(), c.summary.lower()))
        self.call_from_thread(self._set_preload_status, "done")
        return calendars

    def _worker_select_empty(self) -> tuple[list[str], int]:
        service = _calendar_service()
        now_dt = datetime.datetime.now(tz=datetime.timezone.utc)
        time_max = (now_dt + datetime.timedelta(days=WINDOW_DAYS)).isoformat()
        now = now_dt.isoformat()

        empty_ids: list[str] = []
        total = len(self.calendars)
        errors = 0

        for index, calendar_id in enumerate(self.calendars.keys(), start=1):
            info = self.calendars.get(calendar_id)
            summary = info.summary if info else calendar_id
            self.call_from_thread(self._set_select_status, f"checking empty calendars {index}/{total}")
            try:
                events_result = (
                    service.events()
                    .list(
                        calendarId=calendar_id,
                        timeMin=now,
                        timeMax=time_max,
                        maxResults=1,
                        singleEvents=True,
                        orderBy="startTime",
                        showDeleted=False,
                    )
                    .execute()
                )
                has_upcoming = bool(events_result.get("items", []))
                if not has_upcoming:
                    empty_ids.append(calendar_id)
                    if info:
                        info.next_90_days_count = 0
                        info.next_event_date = "-"
                        info.stats_error = None
            except Exception as error:  # noqa: BLE001
                errors += 1
                if info:
                    info.stats_error = str(error)
            self.call_from_thread(self._set_select_status, f"checked {index}/{total}: {summary}")

        self.call_from_thread(self._set_select_status, "done")
        return empty_ids, errors

    def _populate_selection_list(self, calendars: list[CalendarInfo]) -> None:
        skipped_primary = sum(1 for calendar in calendars if calendar.primary)
        skipped_non_owner = sum(
            1
            for calendar in calendars
            if (not calendar.primary) and (calendar.access_role.lower() != "owner")
        )
        selectable = [
            calendar
            for calendar in calendars
            if (not calendar.primary) and (calendar.access_role.lower() == "owner")
        ]

        self.calendars = {calendar.calendar_id: calendar for calendar in selectable}
        selection = self.query_one("#calendar-selection", SelectionList)
        selection.clear_options()
        selection.add_options(
            [
                (
                    calendar.summary,
                    calendar.calendar_id,
                    False,
                )
                for calendar in selectable
            ]
        )
        selection.deselect_all()
        self.query_one("#review-selected", Button).disabled = True
        if skipped_primary:
            self._write_preload_log(
                f"Excluded {skipped_primary} primary calendar(s) from deletion list."
            )
        if skipped_non_owner:
            self._write_preload_log(
                f"Excluded {skipped_non_owner} non-owner calendar(s) from deletion list."
            )

    def _start_review(self, selected_ids: list[str]) -> None:
        self.review_ids = selected_ids
        self._show_step("review")
        self.query_one("#review-log", Log).clear()
        self.review_output_lines = []
        self.query_one("#confirm-delete", Button).label = (
            f"Yes, Delete Selected {len(selected_ids)} Calendars and Events Permanently"
        )
        self._set_review_table([])
        self.query_one("#confirm-delete", Button).disabled = True
        self.query_one("#delete-progress", ProgressBar).update(total=len(selected_ids), progress=0)
        self.query_one("#delete-progress-text", Static).update(f"Review progress: 0/{len(selected_ids)}")
        self._write_review_log(
            f"Loading event stats for {len(selected_ids)} selected calendar(s): last {WINDOW_DAYS} days and next {WINDOW_DAYS} days..."
        )
        self.run_worker(
            lambda: self._worker_prepare_review(selected_ids),
            name="review-stats",
            thread=True,
            exclusive=True,
            exit_on_error=False,
        )

    def _fetch_calendar_stats(self, service, calendar_id: str) -> tuple[int, int, str, str, str | None]:
        now_dt = datetime.datetime.now(tz=datetime.timezone.utc)
        time_max = (now_dt + datetime.timedelta(days=WINDOW_DAYS)).isoformat()
        time_min = (now_dt - datetime.timedelta(days=WINDOW_DAYS)).isoformat()
        now = now_dt.isoformat()

        next_count = 0
        last_count = 0
        next_event_date = "-"
        last_event_date = "-"

        try:
            future_page_token = None
            while True:
                future_result = (
                    service.events()
                    .list(
                        calendarId=calendar_id,
                        timeMin=now,
                        timeMax=time_max,
                        maxResults=2500,
                        singleEvents=True,
                        orderBy="startTime",
                        pageToken=future_page_token,
                        showDeleted=False,
                    )
                    .execute()
                )
                future_items = future_result.get("items", [])
                if next_count == 0 and future_items:
                    first_item = future_items[0]
                    next_event_date = first_item.get("start", {}).get("dateTime") or first_item.get("start", {}).get("date", "-")
                next_count += len(future_items)
                future_page_token = future_result.get("nextPageToken")
                if not future_page_token:
                    break

            past_page_token = None
            while True:
                past_result = (
                    service.events()
                    .list(
                        calendarId=calendar_id,
                        timeMin=time_min,
                        timeMax=now,
                        maxResults=2500,
                        singleEvents=True,
                        orderBy="startTime",
                        pageToken=past_page_token,
                        showDeleted=False,
                    )
                    .execute()
                )
                past_items = past_result.get("items", [])
                last_count += len(past_items)
                if past_items:
                    last_item = past_items[-1]
                    last_event_date = last_item.get("start", {}).get("dateTime") or last_item.get("start", {}).get("date", "-")
                past_page_token = past_result.get("nextPageToken")
                if not past_page_token:
                    break

            return last_count, next_count, next_event_date, last_event_date, None
        except Exception as error:  # noqa: BLE001
            return -1, -1, "ERROR", "ERROR", str(error)

    def _worker_prepare_review(self, selected_ids: list[str]) -> list[tuple[str, int, int, str, str, str | None]]:
        service = _calendar_service()
        rows: list[tuple[str, int, int, str, str, str | None]] = []
        total = len(selected_ids)
        for index, calendar_id in enumerate(selected_ids, start=1):
            info = self.calendars.get(calendar_id)
            summary = info.summary if info else calendar_id
            self.call_from_thread(self._write_review_log, f"[{index}/{total}] Counting: {summary}")
            last_count, next_count, next_date, last_date, error = self._fetch_calendar_stats(service, calendar_id)
            rows.append((calendar_id, last_count, next_count, next_date, last_date, error))
            self.call_from_thread(self._update_review_progress, index, total)
        return rows

    def _worker_delete(self, selected_ids: list[str]) -> list[tuple[str, str, str]]:
        try:
            service = _calendar_service()
        except Exception as error:  # noqa: BLE001
            return [
                (
                    calendar_id,
                    self.calendars.get(
                        calendar_id,
                        CalendarInfo(
                            calendar_id,
                            calendar_id,
                            False,
                            "unknown",
                            None,
                            None,
                            "-",
                            "-",
                        ),
                    ).summary,
                    f"Failed: {error}",
                )
                for calendar_id in selected_ids
            ]

        results: list[tuple[str, str, str]] = []
        total = len(selected_ids)
        for index, calendar_id in enumerate(selected_ids, start=1):
            summary = self.calendars.get(
                calendar_id,
                CalendarInfo(
                    calendar_id,
                    calendar_id,
                    False,
                    "unknown",
                    None,
                    None,
                    "-",
                    "-",
                ),
            ).summary
            self.call_from_thread(self._set_delete_status, f"Deleting {index}/{total}: {summary}")
            self.call_from_thread(self._write_review_log, f"[{index}/{total}] Deleting: {summary}")
            try:
                service.calendars().delete(calendarId=calendar_id).execute()
                results.append((calendar_id, summary, "Deleted"))
            except Exception as error:  # noqa: BLE001
                results.append((calendar_id, summary, f"Failed: {error}"))
            self.call_from_thread(self._update_delete_progress, index, total)
        return results

    def _worker_error_text(self, worker: Worker) -> str:
        if worker.error is None:
            return "Worker failed without exception payload."
        return "".join(traceback.format_exception(type(worker.error), worker.error, worker.error.__traceback__)).strip()

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        worker = event.worker
        if event.state in (WorkerState.PENDING, WorkerState.RUNNING):
            return

        if worker.name == "load-calendars":
            self.query_one("#preload-indicator", LoadingIndicator).display = False
            if event.state == WorkerState.SUCCESS:
                calendars = worker.result or []
                self._populate_selection_list(calendars)
                self._write_preload_log(f"Loaded {len(calendars)} calendars.")
                self._show_step("select")
                return
            if event.state == WorkerState.ERROR:
                self._write_preload_log("ERROR: preload failed")
                self._write_preload_log(self._worker_error_text(worker))
                return
            self._write_preload_log(f"Preload ended with state: {event.state.name}")
            return

        if worker.name == "review-stats":
            if event.state == WorkerState.SUCCESS:
                rows = worker.result or []
                error_count = 0
                display_rows: list[tuple[str, str, str, str, str, str]] = []
                for calendar_id, last_count, next_count, next_date, last_date, error in rows:
                    info = self.calendars.get(calendar_id)
                    summary = info.summary if info else calendar_id
                    role = info.access_role if info else "unknown"
                    if info:
                        info.last_90_days_count = last_count
                        info.next_90_days_count = next_count
                        info.next_event_date = next_date
                        info.last_event_date = last_date
                        info.stats_error = error
                    display_rows.append(
                        (
                            summary,
                            role,
                            "ERR" if last_count < 0 else str(last_count),
                            "ERR" if next_count < 0 else str(next_count),
                            next_date,
                            last_date,
                        )
                    )
                    if error:
                        error_count += 1
                        self._write_review_log(f"ERROR: {summary} -> {error}")
                self._set_review_table(display_rows)
                self.query_one("#confirm-delete", Button).disabled = False
                self.query_one("#delete-progress-text", Static).update(f"Review complete: {len(rows)}/{len(rows)}")
                self._write_review_log(
                    f"Step 4/4: Confirm permanent delete with Yes. Review errors: {error_count}."
                )
                return
            if event.state == WorkerState.ERROR:
                self._write_review_log("ERROR: review stats failed")
                self._write_review_log(self._worker_error_text(worker))
                return
            self._write_review_log(f"Review stats ended with state: {event.state.name}")
            return

        if worker.name == "select-empty":
            if event.state == WorkerState.SUCCESS:
                empty_ids, errors = worker.result or ([], 0)
                selection = self.query_one("#calendar-selection", SelectionList)
                selection.deselect_all()
                for calendar_id in empty_ids:
                    selection.select(calendar_id)
                self._set_select_status(
                    f"selected {len(empty_ids)} empty calendar(s) in next {WINDOW_DAYS} days; errors={errors}"
                )
                return
            if event.state == WorkerState.ERROR:
                self._set_select_status("ERROR selecting empty calendars")
                return
            self._set_select_status(f"select-empty ended with state: {event.state.name}")
            return

        if worker.name == "delete":
            self.query_one("#confirm-delete", Button).disabled = False
            self.query_one("#review-back", Button).disabled = False
            if event.state == WorkerState.SUCCESS:
                deleted = 0
                failed = 0
                for _calendar_id, summary, outcome in worker.result or []:
                    self._write_review_log(f"{summary} -> {outcome}")
                    if outcome == "Deleted":
                        deleted += 1
                    else:
                        failed += 1
                self._write_review_log(f"Delete complete. Deleted={deleted}, Failed={failed}.")
                self.query_one("#delete-progress-text", Static).update(
                    f"Delete complete. Deleted={deleted}, Failed={failed}."
                )
                return
            if event.state == WorkerState.ERROR:
                self._write_review_log("ERROR: delete failed")
                self._write_review_log(self._worker_error_text(worker))
                return
            self._write_review_log(f"Delete ended with state: {event.state.name}")

    def on_selection_list_selected_changed(self, _event: SelectionList.SelectedChanged) -> None:
        self.query_one("#review-selected", Button).disabled = len(self._selected_ids()) == 0

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id

        if button_id == "copy-preload-output":
            self._copy_output_to_clipboard(self.preload_output_lines, self._set_preload_status)
            return
        if button_id == "copy-review-output":
            self._copy_output_to_clipboard(self.review_output_lines, self._set_delete_status)
            return
        if button_id == "select-all":
            self.query_one("#calendar-selection", SelectionList).select_all()
            return
        if button_id == "select-none":
            self.query_one("#calendar-selection", SelectionList).deselect_all()
            return
        if button_id == "select-invert":
            selection = self.query_one("#calendar-selection", SelectionList)
            selected = set(selection.selected)
            for calendar_id in self.calendars:
                if calendar_id in selected:
                    selection.deselect(calendar_id)
                else:
                    selection.select(calendar_id)
            return
        if button_id == "select-empty":
            self._set_select_status(
                f"checking all calendars for upcoming=0 in next {WINDOW_DAYS} days..."
            )
            self.run_worker(
                self._worker_select_empty,
                name="select-empty",
                thread=True,
                exclusive=True,
                exit_on_error=False,
            )
            return
        if button_id == "select-owned":
            selection = self.query_one("#calendar-selection", SelectionList)
            selection.deselect_all()
            owned_ids = [
                calendar_id
                for calendar_id, info in self.calendars.items()
                if info.access_role.lower() == "owner"
            ]
            for calendar_id in owned_ids:
                selection.select(calendar_id)
            self._set_select_status(f"selected {len(owned_ids)} owned calendar(s)")
            return
        if button_id == "reload":
            self._start_preload()
            return
        if button_id == "review-selected":
            selected_ids = self._selected_ids()
            if selected_ids:
                self._start_review(selected_ids)
            return
        if button_id == "review-back":
            self._show_step("select")
            return
        if button_id == "confirm-delete":
            if not self.review_ids:
                return
            self.query_one("#confirm-delete", Button).disabled = True
            self.query_one("#review-back", Button).disabled = True
            self.query_one("#delete-progress", ProgressBar).update(total=len(self.review_ids), progress=0)
            self.query_one("#delete-progress-text", Static).update(f"Delete progress: 0/{len(self.review_ids)}")
            self._write_review_log(f"Running delete on {len(self.review_ids)} selected calendar(s).")
            self.run_worker(
                lambda: self._worker_delete(self.review_ids),
                name="delete",
                thread=True,
                exclusive=True,
                exit_on_error=False,
            )


def _validate_credentials_file(path: str) -> str | None:
    if not os.path.exists(path):
        return f"Missing credentials file: {path}"

    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception as error:  # noqa: BLE001
        return f"Could not parse credentials file {path}: {error}"

    if not isinstance(payload, dict) or ("installed" not in payload and "web" not in payload):
        return (
            f"Invalid credentials file {path}: must contain top-level 'installed' or 'web' client secrets"
        )
    return None


def _run_preflight() -> list[str]:
    errors: list[str] = []
    required_modules = [
        "rich.table",
        "rich_pyfiglet",
        "googleapiclient.discovery",
        "googleapiclient.errors",
        "google_auth_oauthlib.flow",
        "google.oauth2.credentials",
        "google.auth.transport.requests",
    ]
    for module_name in required_modules:
        try:
            importlib.import_module(module_name)
        except Exception as error:  # noqa: BLE001
            errors.append(f"Missing Python dependency '{module_name}': {error}")

    credentials_error = _validate_credentials_file(_credentials_file())
    if credentials_error:
        errors.append(credentials_error)

    return errors


def _print_preflight_errors(errors: list[str]) -> None:
    print("ERROR: Startup preflight failed.")
    for err in errors:
        print(f"- {err}")
    print("Resolve the errors above, then run: python -m google_calendar_prune")


def run() -> None:
    """Module entrypoint."""
    errors = _run_preflight()
    if errors:
        _print_preflight_errors(errors)
        raise SystemExit(2)

    GoogleCalendarPruneApp().run()
