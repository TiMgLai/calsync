"""Tiny CLI used by vdirsyncer's ``password.fetch`` mechanism.

Prints the decrypted CalDAV password for one account to stdout without a
trailing newline. Passwords therefore never appear in the generated vdirsyncer
configuration file.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running as ``python -m calsync.secret_cli`` from any working directory.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from calsync.config import ConfigStore  # noqa: E402
from calsync.secret_store import reveal_secret  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="calsync-secret")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("account_id")
    args = parser.parse_args(argv)
    try:
        store = ConfigStore(Path(args.data_dir))
        account = store.get_account(args.account_id)
        if account is None:
            raise LookupError(f"账户不存在: {args.account_id}")
        password = reveal_secret(account.password_enc)
    except Exception as exc:  # noqa: BLE001 - report a clean message to vdirsyncer
        sys.stderr.write(f"calsync-secret: {exc}\n")
        return 1
    # vdirsyncer runs this command with UTF-8 I/O in the sync runner.
    sys.stdout.buffer.write(password.encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
