"""Reusable Textual widgets adapted from spotbot/Widgets."""

from __future__ import annotations

from pathlib import Path

from .dialog import Dialog
from .menu import Menu, MenuBook, MenuItemList, menuitem

MENU_DIALOG_CSS_PATH = str(
    Path(__file__).resolve().parent / "styles" / "menu_dialog.tcss"
)

__all__ = [
    "Dialog",
    "Menu",
    "MenuBook",
    "MenuItemList",
    "MENU_DIALOG_CSS_PATH",
    "menuitem",
]
