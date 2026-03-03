"""Menu widget adapted from https://github.com/jspv/spotbot (MIT)."""

from __future__ import annotations

from typing import Callable, Optional, Union

from rich.console import RenderableType
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual.message import Message
from textual.reactive import Reactive
from textual.widget import Widget
from textual.widgets import Static

# Type vector for easier reading: (bindchar, description, callback)
menuitem = tuple[Union[str, Text], Union[str, Text], str]
menuentry = menuitem | None


class MenuItemList:
    """A named list of menu items with a title."""

    def __init__(
        self,
        name: str,
        items: list[menuentry] | None = None,
        title: str = "",
    ) -> None:
        self.name = name
        self.items: list[menuentry] = items[:] if items is not None else []
        self.title = Text.from_markup(title)

        # Ensure all descriptions are rich Text so width calculations are reliable.
        for index, item in enumerate(self.items):
            if item is None:
                continue
            bind_char, description, callback = item
            if not isinstance(description, Text):
                description = Text.from_markup(description)
            self.items[index] = (bind_char, description, callback)


class MenuBook:
    """Dictionary-like manager for multiple menu definitions."""

    def __init__(self) -> None:
        self._menus: dict[str, MenuItemList] = {}

    def add(
        self,
        arg1: str | MenuItemList,
        menuitemlist: list[menuentry] | None = None,
        title: str = "",
    ) -> None:
        if isinstance(arg1, str):
            if menuitemlist is None:
                raise ValueError("menuitemlist is required when adding by name")
            newmenu = MenuItemList(arg1, menuitemlist, title)
        else:
            newmenu = arg1

        self._menus[newmenu.name] = newmenu

    def get_menu(self, name: str) -> MenuItemList:
        return self._menus[name]


class Menu(Static):
    """Overlay menu that can push/pop menu stacks and bind per-item hotkeys."""

    # Reactives are descriptors and must be class variables.
    index: Reactive[int] = Reactive(0)
    _show_menu: Reactive[bool] = Reactive(False, always_update=True)

    COMPONENT_CLASSES = {
        "menu--style",
        "menu--key-style",
        "menu--key-description-style",
    }

    # Base menu navigation bindings. Item-specific keys are added dynamically.
    BINDINGS = [
        ("escape", "menu_escape", ""),
        (".", "menu_escape", ""),
        ("down", "menu_down", ""),
        ("up", "menu_up", ""),
        ("enter", "menu_enter", ""),
    ]

    def __init__(
        self,
        arg1: list[menuentry] | MenuItemList | None = None,
        title: str = "",
        refresh_callback: Optional[Callable[[], None]] = None,
        max_size: int = 50,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)

        if arg1 is None:
            self._menu_items: list[menuentry] = []
            self.title = Text.from_markup(title)
            self.menuname: str | None = None
        elif isinstance(arg1, MenuItemList):
            self._menu_items = arg1.items
            self.title = arg1.title
            self.menuname = arg1.name
        else:
            self._menu_items = arg1[:]
            self.title = Text.from_markup(title)
            self.menuname = None

        self.refresh_callback = refresh_callback
        self.max_size = max_size

        # Keep baseline bindings so dynamic item-key bindings can be rebuilt.
        self._base_bindings = self._bindings.copy()

        self.menubook = MenuBook()
        self._focus_state: list[tuple[Widget, bool]] = []
        self._focus_save: Widget | None = None
        self._menu_stack: list[tuple[str | None, list[menuentry], Text]] = []
        self.skip_rows = 0

    class FocusMessage(Message):
        """Message emitted when menu focus is taken/restored."""

        def __init__(self, focustaken: bool = True) -> None:
            self.focustaken = focustaken
            super().__init__()

    def add_menu(
        self,
        menu: str | MenuItemList,
        menulist: list[menuentry] | None = None,
        title: str = "",
    ) -> None:
        if not isinstance(menu, MenuItemList):
            menu = MenuItemList(menu, menulist, title)
        self.menubook.add(menu)

    def load_menu(
        self,
        menu: list[menuentry] | MenuItemList | str,
        title: str = "",
        menuname: str = "",
    ) -> None:
        if isinstance(menu, str):
            menu = self.menubook.get_menu(menu)

        self._menu_stack.append((self.menuname, self._menu_items, self.title))

        if not isinstance(menu, MenuItemList):
            menu = MenuItemList(menuname, menu, title)

        self._menu_items = menu.items
        self.title = menu.title
        self.menuname = menu.name
        self.skip_rows = 0
        self.index = 0

        self._bind_current_menu()
        self._resize_menu()
        self.show_menu()

        if self.refresh_callback is not None:
            self.refresh_callback()

    def show_menu(self) -> None:
        if self._show_menu:
            return
        self._show_menu = True
        self._override_focus()

    def hide_menu(self) -> None:
        if not self._show_menu:
            return
        self._show_menu = False
        self._restore_focus()

    def watch__show_menu(self, show_menu: bool) -> None:
        self.app.set_class(show_menu, "-show-menu")

    def _resize_menu(self) -> None:
        hotkey_padding = 4
        menu_chrome = 5

        longest_desc_len = 0
        for item in self._menu_items:
            if item is None:
                continue
            longest_desc_len = max(longest_desc_len, len(item[1]))
        longest_desc_len = longest_desc_len + hotkey_padding + menu_chrome
        longest_desc_len = max(longest_desc_len, len(self.title) + menu_chrome)

        self.styles.width = min(longest_desc_len, self.max_size)

    def _bind_current_menu(self) -> None:
        self._bindings = self._base_bindings.copy()

        for item in self._menu_items:
            if item is None:
                continue
            bind_char, _description, callback = item
            key = bind_char.plain if isinstance(bind_char, Text) else str(bind_char)
            if not key:
                continue
            self._bindings.bind(key.lower(), callback, show=False)
            if len(key) == 1 and key.isalpha():
                self._bindings.bind(key.upper(), callback, show=False)

    def _override_focus(self) -> None:
        """Disable focus on siblings and capture focus for the menu."""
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

    async def pop_menu(self, pop_all: bool = False) -> None:
        """Recover previous menu state (or original pre-menu state)."""
        if not self._menu_stack:
            self.hide_menu()
            return

        state: tuple[str | None, list[menuentry], Text] | None = None
        if pop_all:
            while self._menu_stack:
                state = self._menu_stack.pop()
        else:
            state = self._menu_stack.pop()

        if state is None:
            self.hide_menu()
            return

        self.menuname, self._menu_items, self.title = state
        self.skip_rows = 0
        self.index = 0

        if self.menuname is None:
            self._bindings = self._base_bindings.copy()
            self.hide_menu()
        else:
            self._bind_current_menu()
            self._resize_menu()
            self.show_menu()

        if self.refresh_callback is not None:
            self.refresh_callback()

    async def action_menu_enter(self) -> None:
        if self.index == 0 or not self._menu_items:
            return

        selected = self._menu_items[self.index - 1]
        if selected is None:
            return

        callback = selected[2]
        if callback.startswith("app."):
            await self.app.run_action(callback)
        else:
            await self.run_action(callback)

    def action_load_menu(self, menuname: str) -> None:
        self.load_menu(menuname)

    def action_menu_up(self) -> None:
        if not self._menu_items:
            return

        while True:
            if self.index <= 1:
                self.index = len(self._menu_items)
            else:
                self.index -= 1
            if self._menu_items[self.index - 1] is not None:
                break

    def action_menu_down(self) -> None:
        if not self._menu_items:
            return

        while True:
            if self.index >= len(self._menu_items):
                self.index = 1
            else:
                self.index += 1
            if self._menu_items[self.index - 1] is not None:
                break

    async def action_menu_backout(self) -> None:
        await self.pop_menu()

    async def action_menu_escape(self) -> None:
        await self.pop_menu(pop_all=True)

    def render(self) -> RenderableType:
        menu_style = self.get_component_rich_style("menu--style")
        key_style = self.get_component_rich_style("menu--key-style")
        key_description_style = self.get_component_rich_style(
            "menu--key-description-style"
        )
        space_style = Style(bgcolor=menu_style.bgcolor, color=menu_style.bgcolor)

        menu_chrome = 4  # Unusable rows consumed by panel chrome/padding.
        menu_max_rows = max(1, self.size.height - menu_chrome)
        subtitle = ""

        menu_table = Table.grid()
        menu_table.add_column("key", justify="left", width=3, style=key_style)
        menu_table.add_column("space", width=2, style=space_style)
        menu_table.add_column("action", justify="left", style=key_description_style)

        if len(self._menu_items) > menu_max_rows:
            top = 1 if self.index == 0 else (self.skip_rows + 1)
            bottom = top + menu_max_rows - 1

            if self.index == len(self._menu_items):
                self.skip_rows = self.index - menu_max_rows
            elif self.index >= bottom and bottom < len(self._menu_items):
                self.skip_rows = self.index - menu_max_rows + 1

            if self.index == 1:
                self.skip_rows = 0
            elif self.index <= top and top != 1:
                self.skip_rows = self.index - 2

            top = 1 if self.index == 0 else (self.skip_rows + 1)
            bottom = top + menu_max_rows - 1
            if top == 1:
                subtitle = "▼  more  ▼"
            elif bottom == len(self._menu_items):
                subtitle = "▲  more  ▲"
            else:
                subtitle = "▼▲ more ▼▲"

        row_count = 0
        for count, item in enumerate(self._menu_items):
            if count < self.skip_rows:
                continue
            if row_count >= menu_max_rows:
                break

            row_count += 1
            if item is None:
                menu_table.add_row("", "")
                continue

            bind_char, description, callback = item
            if self.index == (count + 1):
                menu_table.add_row(f"({bind_char})", "", description, style="reverse")
            else:
                key_text = Text.assemble(
                    f"({bind_char})",
                    meta={"@click": callback},
                )
                menu_table.add_row(key_text, "", description)

        return Panel(
            menu_table,
            title=self.title,
            style=menu_style,
            padding=(1, 1),
            subtitle=subtitle,
        )
