"""Windows-compatible launcher for vdirsyncer 0.21.

vdirsyncer's ``atomic_write(overwrite=True)`` calls ``os.rename(src, dest)``,
which raises ``FileExistsError`` (WinError 183) on Windows whenever the target
already exists. Every update of an existing local ``.ics`` file and every
rewrite of a status file hits this bug, and upstream currently only prints a
"does not support Windows" warning (pimutils/vdirsyncer#535).

This module replaces that helper with an ``os.replace``-based implementation
*before* importing vdirsyncer's CLI/storage modules, then runs the unmodified
vdirsyncer command line. Run it as::

    python -m calsync.vdirsyncer_shim -c <config> discover|sync <pair>
"""

from __future__ import annotations

import contextlib
import os
import sys
import tempfile


@contextlib.contextmanager
def windows_safe_atomic_write(dest, mode="wb", overwrite=False):
    """Drop-in replacement for ``vdirsyncer.utils.atomic_write``."""
    if "w" not in mode:
        raise RuntimeError("`atomic_write` requires write access")

    directory = os.path.dirname(os.path.abspath(dest))
    fd, src = tempfile.mkstemp(prefix=os.path.basename(dest), dir=directory)
    file = os.fdopen(fd, mode=mode)
    try:
        yield file
    except BaseException:
        with contextlib.suppress(Exception):
            file.close()
        with contextlib.suppress(OSError):
            os.unlink(src)
        raise
    else:
        file.flush()
        file.close()
        if overwrite:
            # os.replace is atomic and, unlike os.rename, replaces existing
            # files on Windows as well.
            os.replace(src, dest)
        else:
            # Exclusive creation: refuse to clobber an existing file, which is
            # what vdirsyncer relies on to detect local/remote conflicts.
            # Replacing directly avoids the extra temp file that upstream's
            # hard-link + unlink dance leaves behind if the unlink fails.
            if os.path.exists(dest):
                with contextlib.suppress(OSError):
                    os.unlink(src)
                raise FileExistsError(dest)
            os.replace(src, dest)


def install_patch():
    """Patch vdirsyncer before any of its modules bind ``atomic_write``."""
    import vdirsyncer.utils as vu

    vu.atomic_write = windows_safe_atomic_write
    return vu


def main(argv: list[str] | None = None) -> int:
    install_patch()
    from vdirsyncer.cli import app  # imported after the patch on purpose

    args = list(sys.argv[1:] if argv is None else argv)
    app.main(args=args, prog_name="vdirsyncer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
