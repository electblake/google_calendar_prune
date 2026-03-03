"""Textual shell layout for hosting multiple embedded apps."""

from __future__ import annotations

from dataclasses import dataclass

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    RadioButton,
    RadioSet,
    Rule,
    Select,
    Static,
    Switch,
    TabbedContent,
    TabPane,
)
from textual_widgets import Dialog, MENU_DIALOG_CSS_PATH, Menu, MenuItemList


@dataclass(frozen=True)
class PageSpec:
    """Top-level page metadata."""

    page_id: str
    title: str
    subtitle: str


PAGES: tuple[PageSpec, ...] = (
    PageSpec("workspace", "Workspace", "Primary canvases for embedded tools"),
    PageSpec("operations", "Operations", "Monitoring, logs, and automation control"),
    PageSpec("reports", "Reports", "Outputs, exports, and audit views"),
    PageSpec("settings", "Settings", "Environment, integrations, and preferences"),
)
PAGES_BY_ID = {page.page_id: page for page in PAGES}


class EmbeddedAppsShell(App[None]):
    """Navigation-first shell for embedding app surfaces later."""

    TITLE = "Embedded Apps Shell"
    CSS_PATH = ["main.tcss", MENU_DIALOG_CSS_PATH]
    BINDINGS = [
        Binding("q", "quit", "Quit", show=True),
        Binding(".", "open_main_menu", "Menu", show=True),
        Binding("1", "show_page('workspace')", "Workspace", show=True),
        Binding("2", "show_page('operations')", "Operations", show=True),
        Binding("3", "show_page('reports')", "Reports", show=True),
        Binding("4", "show_page('settings')", "Settings", show=True),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Container(id="shell"):
            yield Static(id="shell-title")
            with TabbedContent(initial=PAGES[0].page_id, id="main-tabs"):
                for page in PAGES:
                    with TabPane(page.title, id=page.page_id):
                        with Container(id=f"{page.page_id}-page", classes="page"):
                            if page.page_id == "settings":
                                yield Static(page.subtitle, classes="page-description")
                                with Container(id="settings-pane", classes="settings-pane"):
                                    with TabbedContent(initial="settings-general", id="settings-tabs", classes="settings-tabs"):
                                        with TabPane("General", id="settings-general"):
                                            with VerticalScroll(classes="settings-scroll"):
                                                yield Static("Core defaults", classes="muted")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Workspace label", classes="field-label")
                                                    yield Input(placeholder="Team Console", id="settings-workspace-label")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Default region", classes="field-label")
                                                    yield Select.from_values(
                                                        ["us-east1", "us-west1", "europe-west1", "asia-southeast1"],
                                                        id="settings-default-region",
                                                    )
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Report cadence", classes="field-label")
                                                    yield Select.from_values(
                                                        ["Daily", "Weekly", "Monthly"],
                                                        id="settings-report-cadence",
                                                    )
                                                yield Rule(line_style="heavy")
                                                yield Static("Operator preferences", classes="muted")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Enable notifications", classes="field-label")
                                                    yield Switch(value=True, id="settings-enable-notifications")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Auto-save form drafts", classes="field-label")
                                                    yield Switch(value=True, id="settings-autosave")
                                                yield Checkbox("Show destructive action confirmations", True, id="settings-confirm-destructive")
                                                with Horizontal(classes="settings-actions"):
                                                    yield Button("Reset", id="settings-general-reset")
                                                    yield Button("Save General", variant="primary", id="settings-general-save")

                                        with TabPane("Integrations", id="settings-integrations"):
                                            with VerticalScroll(classes="settings-scroll"):
                                                yield Static("Connection settings", classes="muted")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Primary API endpoint", classes="field-label")
                                                    yield Input(placeholder="https://api.example.com", id="settings-api-endpoint")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("OAuth client id", classes="field-label")
                                                    yield Input(placeholder="client-id.apps.googleusercontent.com", id="settings-client-id")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Access mode", classes="field-label")
                                                    yield Select.from_values(
                                                        ["Disabled", "Read-only", "Read / Write"],
                                                        id="settings-access-mode",
                                                    )
                                                yield Rule()
                                                yield Checkbox("Enable Gmail sync connector", id="settings-enable-gmail")
                                                yield Checkbox("Enable Calendar sync connector", id="settings-enable-calendar")
                                                yield Checkbox("Retry transient API errors automatically", True, id="settings-retry-errors")
                                                with Horizontal(classes="settings-actions"):
                                                    yield Button("Test Connection", id="settings-test-connection")
                                                    yield Button("Save Integrations", variant="primary", id="settings-integrations-save")

                                        with TabPane("Safety", id="settings-safety"):
                                            with VerticalScroll(classes="settings-scroll"):
                                                yield Static("Deletion guardrails", classes="muted")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Require second confirmation", classes="field-label")
                                                    yield Switch(value=True, id="settings-second-confirm")
                                                with Horizontal(classes="form-row"):
                                                    yield Static("Dry-run by default", classes="field-label")
                                                    yield Switch(value=True, id="settings-dry-run-default")
                                                yield Rule(line_style="double")
                                                yield Static("Default delete policy", classes="muted")
                                                with RadioSet(id="settings-delete-policy"):
                                                    yield RadioButton("Block deletes unless explicitly enabled", value=True)
                                                    yield RadioButton("Allow deletes for labels only")
                                                    yield RadioButton("Allow deletes for all resource types")
                                                with Horizontal(classes="settings-actions"):
                                                    yield Button.warning("Revoke Tokens", id="settings-revoke-tokens")
                                                    yield Button.error("Reset All Settings", id="settings-reset-all")
                            else:
                                with Horizontal(classes="page-body"):
                                    with Container(classes="left-rail", id=f"{page.page_id}-nav"):
                                        yield Static(
                                            "\n".join(
                                                [
                                                    f"- {spec.title} ({spec.page_id})"
                                                    for spec in PAGES
                                                ]
                                            ),
                                            classes="muted",
                                        )
                                    with Container(classes="center-pane"):
                                        yield Static(page.subtitle, classes="page-description")
                                        with TabbedContent(
                                            initial=f"{page.page_id}-single",
                                            id=f"{page.page_id}-tabs",
                                            classes="page-tabs",
                                        ):
                                            with TabPane("Single Canvas", id=f"{page.page_id}-single"):
                                                yield Static(
                                                    "Primary Embed Slot\n\nAttach one full-screen app surface here.",
                                                    classes="embed-slot",
                                                    id=f"{page.page_id}-single-slot",
                                                )
                                            with TabPane("Split Canvas", id=f"{page.page_id}-split"):
                                                with Horizontal(classes="slot-row"):
                                                    yield Static(
                                                        "Left Embed Slot\n\nIdeal for navigation-heavy tools.",
                                                        classes="embed-slot",
                                                        id=f"{page.page_id}-split-left",
                                                    )
                                                    yield Static(
                                                        "Right Embed Slot\n\nIdeal for detail panes or live views.",
                                                        classes="embed-slot",
                                                        id=f"{page.page_id}-split-right",
                                                    )
                                            with TabPane("Pipeline", id=f"{page.page_id}-pipeline"):
                                                with Horizontal(classes="slot-row"):
                                                    yield Static("Input App", classes="embed-slot")
                                                    yield Static("Processing App", classes="embed-slot")
                                                    yield Static("Output App", classes="embed-slot")
        yield Footer()
        yield Menu(id="shell-menu")
        yield Dialog(id="shell-dialog")

    def on_mount(self) -> None:
        self._menu_widget = self.query_one("#shell-menu", Menu)
        self._dialog_widget = self.query_one("#shell-dialog", Dialog)
        self._configure_main_menu()

        self.query_one("#shell-title", Static).update(self._build_app_banner())
        for page in PAGES:
            self.query_one(f"#{page.page_id}-page", Container).border_title = f"{page.title} Hub"
            if page.page_id != "settings":
                self.query_one(f"#{page.page_id}-nav", Container).border_title = "Navigation"
        self._activate_page(PAGES[0].page_id)

    def action_show_page(self, page_id: str) -> None:
        """Keyboard action to switch top-level pages."""
        self._activate_page(page_id)

    def action_open_main_menu(self) -> None:
        """Open the main navigation/action menu."""
        self._menu_widget.load_menu("main")

    def action_confirm_quit(self) -> None:
        """Show a Yes/No dialog before quitting."""
        self._dialog_widget.confirm_action = "app.quit"
        self._dialog_widget.noconfirm_action = "close_dialog"
        self._dialog_widget.set_message("[bold]Quit Embedded Apps Shell?[/bold]")
        self._dialog_widget.show_dialog()

    def _activate_page(self, page_id: str) -> None:
        page = PAGES_BY_ID.get(page_id)
        if page is None:
            return
        self.query_one("#main-tabs", TabbedContent).active = page.page_id

    def _configure_main_menu(self) -> None:
        menu_items = [
            ("1", "Open Workspace page", "app.show_page('workspace')"),
            ("2", "Open Operations page", "app.show_page('operations')"),
            ("3", "Open Reports page", "app.show_page('reports')"),
            ("4", "Open Settings page", "app.show_page('settings')"),
            None,
            ("q", "Quit (confirm)", "app.confirm_quit"),
        ]
        self._menu_widget.add_menu(
            MenuItemList("main", menu_items, title="[b]Main Menu[/b]")
        )

    def _build_app_banner(self):
        from rich.align import Align
        from rich.text import Text

        title = "Embedded Apps Shell"
        try:
            from rich_pyfiglet import RichFiglet

            banner = RichFiglet(title, font="standard", colors=["cyan", "blue"])
            return Align.center(banner)
        except Exception:  # noqa: BLE001
            return Align.center(Text(title, style="bold cyan"))


def run() -> None:
    """Module entrypoint."""
    EmbeddedAppsShell().run()
