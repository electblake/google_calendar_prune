"""Minimal Textual workflow: load, select, review, confirm delete."""

from __future__ import annotations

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

WRITE_SCOPE = "https://www.googleapis.com/auth/gmail.labels"
REPO_ROOT = Path(__file__).resolve().parents[1]
HARDCODED_CREDENTIALS_FILE = str(REPO_ROOT / "credentials.json")
HARDCODED_TOKEN_FILE = str(REPO_ROOT / "token.json")


@dataclass
class LabelInfo:
    """Label row and optional computed message/thread stats."""

    label_id: str
    name: str
    label_type: str
    messages_total: int | None
    messages_unread: int | None
    threads_total: int | None
    threads_unread: int | None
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


def _gmail_service():
    from googleapiclient.discovery import build

    return build("gmail", "v1", credentials=_get_credentials(), cache_discovery=False)


class GmailLabelPruneApp(App[None]):
    """Simple prune flow app."""

    TITLE = "Gmail Label Prune"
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
    #label-selection { height: 1fr; }
    #review-table { height: 1fr; }
    #label-list-panel {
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
        self.labels: dict[str, LabelInfo] = {}
        self.review_ids: list[str] = []
        self.preload_output_lines: list[str] = []
        self.review_output_lines: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with ContentSwitcher(initial="preload", id="steps"):
            with Container(id="preload"):
                yield Static(id="preload-banner")
                yield Static("Step 1/4: Load labels")
                with Horizontal():
                    yield LoadingIndicator(id="preload-indicator")
                    yield Static("Labels loaded: 0/0", id="preload-count")
                yield ProgressBar(total=1, show_eta=False, id="preload-progress")
                yield Static("Status: idle", id="preload-status")
                with Horizontal(id="preload-actions"):
                    yield Button("Copy Output", id="copy-preload-output")
                yield Log(id="preload-log")

            with Container(id="select"):
                with Container(id="label-list-panel"):
                    yield SelectionList(id="label-selection")
                with Horizontal(id="select-actions"):
                    yield Button("Select All", id="select-all")
                    yield Button("Select None", id="select-none")
                    yield Button("Invert", id="select-invert")
                    yield Button("Select User Labels", id="select-user")
                    yield Button("Review Selected", id="review-selected", variant="primary", disabled=True)
                    yield Button("Reload", id="reload")

            with Container(id="review"):
                yield Static("Step 3/4: Review")
                yield Static(id="review-table")
                yield ProgressBar(total=1, show_eta=False, id="delete-progress")
                yield Static("Delete progress: 0/0", id="delete-progress-text")
                yield Log(id="review-log")
                with Horizontal(id="review-actions"):
                    yield Button("Back to Label List", id="review-back")
                    yield Button("Copy Output", id="copy-review-output")
                    yield Button("Yes, Delete Permanently", id="confirm-delete", variant="error", disabled=True)

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#label-list-panel", Container).border_title = "Step 2/4: Select labels to prune"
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
        return list(self.query_one("#label-selection", SelectionList).selected)

    def _set_preload_progress(self, done: int, total: int) -> None:
        self.query_one("#preload-count", Static).update(f"Labels loaded: {done}/{total}")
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

        title = "gmail_label_prune"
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
        table.add_column("label", overflow="fold")
        table.add_column("type", width=10)
        table.add_column("msgs", justify="right", width=8)
        table.add_column("threads", justify="right", width=8)
        table.add_column("unread msgs", justify="right", width=12)
        table.add_column("unread threads", justify="right", width=14)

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
        self.query_one("#preload-count", Static).update("Labels loaded: 0/0")
        self.query_one("#preload-progress", ProgressBar).update(total=1, progress=0)
        self.query_one("#preload-status", Static).update("Status: starting")
        self.query_one("#preload-log", Log).clear()
        self.preload_output_lines = []
        self._write_preload_log("Starting label preload...")
        self.run_worker(
            self._worker_load_labels,
            name="load-labels",
            thread=True,
            exclusive=True,
            exit_on_error=False,
        )

    def _worker_load_labels(self) -> list[LabelInfo]:
        self.call_from_thread(self._set_preload_status, "authenticating")
        self.call_from_thread(self._write_preload_log, "Authenticating with Gmail API...")
        service = _gmail_service()
        self.call_from_thread(self._set_preload_status, "loading label list")
        self.call_from_thread(self._write_preload_log, "Authentication complete. Fetching label list...")

        result = service.users().labels().list(userId="me").execute()
        items: list[dict] = result.get("labels", [])
        total = len(items)

        self.call_from_thread(self._set_preload_progress, 0, total)
        self.call_from_thread(self._write_preload_log, f"Loaded {total} labels.")
        self.call_from_thread(self._set_preload_status, f"building list 0/{total}")

        labels: list[LabelInfo] = []
        for index, item in enumerate(items, start=1):
            label_id = item.get("id", "")
            name = item.get("name") or label_id
            label_type = item.get("type", "unknown")
            labels.append(
                LabelInfo(
                    label_id=label_id,
                    name=name,
                    label_type=label_type,
                    messages_total=item.get("messagesTotal"),
                    messages_unread=item.get("messagesUnread"),
                    threads_total=item.get("threadsTotal"),
                    threads_unread=item.get("threadsUnread"),
                    stats_error=None,
                )
            )
            self.call_from_thread(self._set_preload_progress, index, total)
            self.call_from_thread(self._set_preload_status, f"building list {index}/{total}")

        labels.sort(key=lambda label: (label.label_type != "user", label.name.lower()))
        self.call_from_thread(self._set_preload_status, "done")
        return labels

    def _populate_selection_list(self, labels: list[LabelInfo]) -> None:
        system_labels = [label for label in labels if label.label_type.lower() == "system"]
        selectable = [label for label in labels if label.label_type.lower() == "user"]

        self.labels = {label.label_id: label for label in selectable}
        selection = self.query_one("#label-selection", SelectionList)
        selection.clear_options()
        selection.add_options(
            [
                (
                    label.name,
                    label.label_id,
                    False,
                )
                for label in selectable
            ]
        )
        selection.deselect_all()
        self.query_one("#review-selected", Button).disabled = True

        if system_labels:
            self._write_preload_log(
                f"Excluded {len(system_labels)} system label(s); Gmail only allows deleting user labels."
            )

    def _start_review(self, selected_ids: list[str]) -> None:
        self.review_ids = selected_ids
        self._show_step("review")
        self.query_one("#review-log", Log).clear()
        self.review_output_lines = []
        self.query_one("#confirm-delete", Button).label = (
            f"Yes, Delete Selected {len(selected_ids)} Labels Permanently"
        )
        self._set_review_table([])
        self.query_one("#confirm-delete", Button).disabled = True
        self.query_one("#delete-progress", ProgressBar).update(total=len(selected_ids), progress=0)
        self.query_one("#delete-progress-text", Static).update(f"Review progress: 0/{len(selected_ids)}")
        self._write_review_log(
            f"Loading stats for {len(selected_ids)} selected label(s)..."
        )
        self.run_worker(
            lambda: self._worker_prepare_review(selected_ids),
            name="review-stats",
            thread=True,
            exclusive=True,
            exit_on_error=False,
        )

    def _fetch_label_stats(self, service, label_id: str) -> tuple[int, int, int, int, str | None]:
        try:
            payload = service.users().labels().get(userId="me", id=label_id).execute()
            return (
                int(payload.get("messagesTotal", 0)),
                int(payload.get("threadsTotal", 0)),
                int(payload.get("messagesUnread", 0)),
                int(payload.get("threadsUnread", 0)),
                None,
            )
        except Exception as error:  # noqa: BLE001
            return -1, -1, -1, -1, str(error)

    def _worker_prepare_review(self, selected_ids: list[str]) -> list[tuple[str, int, int, int, int, str | None]]:
        service = _gmail_service()
        rows: list[tuple[str, int, int, int, int, str | None]] = []
        total = len(selected_ids)
        for index, label_id in enumerate(selected_ids, start=1):
            info = self.labels.get(label_id)
            name = info.name if info else label_id
            self.call_from_thread(self._write_review_log, f"[{index}/{total}] Loading: {name}")
            msg_total, thread_total, msg_unread, thread_unread, error = self._fetch_label_stats(service, label_id)
            rows.append((label_id, msg_total, thread_total, msg_unread, thread_unread, error))
            self.call_from_thread(self._update_review_progress, index, total)
        return rows

    def _worker_delete(self, selected_ids: list[str]) -> list[tuple[str, str, str]]:
        try:
            service = _gmail_service()
        except Exception as error:  # noqa: BLE001
            return [
                (
                    label_id,
                    self.labels.get(
                        label_id,
                        LabelInfo(
                            label_id,
                            label_id,
                            "unknown",
                            None,
                            None,
                            None,
                            None,
                        ),
                    ).name,
                    f"Failed: {error}",
                )
                for label_id in selected_ids
            ]

        results: list[tuple[str, str, str]] = []
        total = len(selected_ids)
        for index, label_id in enumerate(selected_ids, start=1):
            name = self.labels.get(
                label_id,
                LabelInfo(
                    label_id,
                    label_id,
                    "unknown",
                    None,
                    None,
                    None,
                    None,
                ),
            ).name
            self.call_from_thread(self._set_delete_status, f"Deleting {index}/{total}: {name}")
            self.call_from_thread(self._write_review_log, f"[{index}/{total}] Deleting: {name}")
            try:
                service.users().labels().delete(userId="me", id=label_id).execute()
                results.append((label_id, name, "Deleted"))
            except Exception as error:  # noqa: BLE001
                results.append((label_id, name, f"Failed: {error}"))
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

        if worker.name == "load-labels":
            self.query_one("#preload-indicator", LoadingIndicator).display = False
            if event.state == WorkerState.SUCCESS:
                labels = worker.result or []
                self._populate_selection_list(labels)
                self._write_preload_log(f"Loaded {len(labels)} labels.")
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
                for label_id, msg_total, thread_total, msg_unread, thread_unread, error in rows:
                    info = self.labels.get(label_id)
                    name = info.name if info else label_id
                    label_type = info.label_type if info else "unknown"
                    if info:
                        info.messages_total = msg_total
                        info.threads_total = thread_total
                        info.messages_unread = msg_unread
                        info.threads_unread = thread_unread
                        info.stats_error = error
                    display_rows.append(
                        (
                            name,
                            label_type,
                            "ERR" if msg_total < 0 else str(msg_total),
                            "ERR" if thread_total < 0 else str(thread_total),
                            "ERR" if msg_unread < 0 else str(msg_unread),
                            "ERR" if thread_unread < 0 else str(thread_unread),
                        )
                    )
                    if error:
                        error_count += 1
                        self._write_review_log(f"ERROR: {name} -> {error}")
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

        if worker.name == "delete":
            self.query_one("#confirm-delete", Button).disabled = False
            self.query_one("#review-back", Button).disabled = False
            if event.state == WorkerState.SUCCESS:
                deleted = 0
                failed = 0
                for _label_id, name, outcome in worker.result or []:
                    self._write_review_log(f"{name} -> {outcome}")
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
            self.query_one("#label-selection", SelectionList).select_all()
            return
        if button_id == "select-none":
            self.query_one("#label-selection", SelectionList).deselect_all()
            return
        if button_id == "select-invert":
            selection = self.query_one("#label-selection", SelectionList)
            selected = set(selection.selected)
            for label_id in self.labels:
                if label_id in selected:
                    selection.deselect(label_id)
                else:
                    selection.select(label_id)
            return
        if button_id == "select-user":
            selection = self.query_one("#label-selection", SelectionList)
            selection.deselect_all()
            user_ids = [
                label_id
                for label_id, info in self.labels.items()
                if info.label_type.lower() == "user"
            ]
            for label_id in user_ids:
                selection.select(label_id)
            self._set_select_status(f"selected {len(user_ids)} user label(s)")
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
            self._write_review_log(f"Running delete on {len(self.review_ids)} selected label(s).")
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
    print("Resolve the errors above, then run: python -m gmail_label_prune")


def run() -> None:
    """Module entrypoint."""
    errors = _run_preflight()
    if errors:
        _print_preflight_errors(errors)
        raise SystemExit(2)

    GmailLabelPruneApp().run()
