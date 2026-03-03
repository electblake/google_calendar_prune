# textual_widgets

Reusable Textual widgets ported from `jspv/spotbot`:

- `Menu`
- `Dialog`

## Quick usage

```python
from textual.app import App
from textual_widgets import Dialog, Menu, MENU_DIALOG_CSS_PATH


class MyApp(App):
    CSS_PATH = ["app.tcss", MENU_DIALOG_CSS_PATH]
```
