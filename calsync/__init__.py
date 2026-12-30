"""CalSync: CalDAV synchronization and JSON backup service with a web console."""

from __future__ import annotations

import sys
from pathlib import Path

__version__ = "1.0.0"
APP_NAME = "CalSync"


def python_executable() -> str:
    """Return the interpreter to use for child Python processes.

    Under pywin32's ``PythonService.exe`` (or ``pythonservice.exe`` in a venv)
    ``sys.executable`` is the service stub rather than a Python interpreter, so
    ``-m calsync...`` would not work. Fall back to the venv's ``python.exe``.
    """
    exe = Path(sys.executable)
    if exe.name.lower().startswith("python"):
        return str(exe)
    for candidate in (
        exe.parent / "Scripts" / "python.exe",
        exe.parent / "python.exe",
        exe.with_name("python.exe"),
    ):
        if candidate.is_file():
            return str(candidate)
    return str(exe)
