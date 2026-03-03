"""Dialog widget adapted from https://github.com/jspv/spotbot (MIT)."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.reactive import Reactive
from textual.widget import Widget
from textual.widgets import Button, Static
from textual.binding import Binding
from textual.containers import Container, Horizontal


class Dialog(Static):
    """Display a modal Yes/No dialog with configurable actions."""

    _show_dialog = Reactive(False)

    BINDINGS = [
        Binding("escape", "close_dialog", show=False),
        Binding("y", "run_confirm_binding('dialog_y')", "Yes", show=False),
        Binding("n", "run_confirm_binding('dialog_n')", "No", show=False),
        Binding("enter", "run_confirm_binding('dialog_y')", show=False),
    ]

    def __init__(
        self,
        confirm_action: str | None = None,
        noconfirm_action: str | None = None,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(name=name, id=id, classes=classes)
        self.confirm_action = confirm_action
        self.noconfirm_action = noconfirm_action
        self.message = ""

        self._focus_state: list[tuple[Widget, bool]] = []
        self._focus_save: Widget | None = None

    class FocusMessage(Message):
        """Message emitted when dialog focus is taken/restored."""

        def __init__(self, focustaken: bool = True) -> None:
            self.focustaken = focustaken
            super().__init__()

    def compose(self) -> ComposeResult:
        yield Container(
            Static(self.message, id="dialog_question"),
            Horizontal(
                Button("Yes", variant="success", id="dialog_y"),
                Button("No", variant="error", id="dialog_n"),
                classes="dialog_buttons",
            ),
            id="dialog",
        )

    def watch__show_dialog(self, show_dialog: bool) -> None:
        self.app.set_class(show_dialog, "-show-dialog")

    def set_message(self, message: str) -> None:
        self.message = message
        if self.is_mounted:
            self.query_one("#dialog_question", Static).update(message)

    def show_dialog(self) -> None:
        if self._show_dialog:
            return
        self._override_focus()
        self._show_dialog = True

    def action_close_dialog(self) -> None:
        self._restore_focus()
        self._show_dialog = False

    async def action_run_confirm_binding(self, answer: str) -> None:
        if answer == "dialog_y":
            action = self.confirm_action
        elif answer == "dialog_n":
            action = self.noconfirm_action
        else:
            raise ValueError(f"Unknown dialog answer id: {answer}")

        if action is None:
            return
        if action.startswith("app."):
            await self.app.run_action(action)
        else:
            await self.run_action(action)

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        assert button_id is not None
        await self.action_run_confirm_binding(button_id)

    def _override_focus(self) -> None:
        """Disable focus on siblings and capture focus for the dialog."""
        self._focus_state.clear()
        self._focus_save = self.app.focused

        for widget in self.app.screen.focus_chain:
            self._focus_state.append((widget, widget.can_focus))
            widget.can_focus = False

        self.can_focus = True
        self.focus()
        self.post_message(self.FocusMessage(focustaken=True))

    def _restore_focus(self) -> None:
        """Restore prior focusability and focused widget."""
        while self._focus_state:
            widget, original_can_focus = self._focus_state.pop()
            widget.can_focus = original_can_focus
        if self._focus_save is not None:
            self.app.set_focus(self._focus_save)
        self.post_message(self.FocusMessage(focustaken=False))
