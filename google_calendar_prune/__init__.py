"""Google Calendar prune package."""


def run() -> None:
    """Lazy entrypoint to avoid importing heavy dependencies at package import time."""
    from .main import run as _run

    _run()


__all__ = ["run"]
