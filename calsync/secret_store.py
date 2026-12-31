"""Secret protection helpers.

Passwords are encrypted at rest with Windows DPAPI (machine scope) so that the
background service can decrypt them regardless of the account it runs under.
On non-Windows platforms a clearly-labelled base64 fallback is used (tests/CI
only); it is obfuscation, not encryption.
"""

from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

DPAPI_PREFIX = "dpapi-machine:"
B64_PREFIX = "b64:"
_CRYPTPROTECT_LOCAL_MACHINE = 0x1
_CRYPTPROTECT_UI_FORBIDDEN = 0x4


class SecretError(RuntimeError):
    """Raised when a stored secret cannot be decrypted."""


if sys.platform == "win32":  # pragma: no cover - exercised on Windows

    class _DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    _crypt32.CryptProtectData.restype = wintypes.BOOL
    _crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    _crypt32.CryptUnprotectData.restype = wintypes.BOOL
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p

    def _dpapi(protect: bool, data: bytes) -> bytes:
        buf = ctypes.create_string_buffer(data, max(len(data), 1))
        blob_in = _DataBlob(
            len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))
        )
        blob_out = _DataBlob()
        flags = _CRYPTPROTECT_LOCAL_MACHINE | _CRYPTPROTECT_UI_FORBIDDEN
        if protect:
            ok = _crypt32.CryptProtectData(
                ctypes.byref(blob_in), None, None, None, None, flags,
                ctypes.byref(blob_out),
            )
            action = "CryptProtectData"
        else:
            ok = _crypt32.CryptUnprotectData(
                ctypes.byref(blob_in), None, None, None, None, flags,
                ctypes.byref(blob_out),
            )
            action = "CryptUnprotectData"
        if not ok:
            err = ctypes.get_last_error()
            raise OSError(err, f"{action} failed: {ctypes.FormatError(err)}")
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            _kernel32.LocalFree(blob_out.pbData)

    _HAS_DPAPI = True
else:  # pragma: no cover - Linux/macOS fallback
    _HAS_DPAPI = False


def protect_secret(plain: str) -> str:
    """Return an opaque, persistable representation of ``plain``."""
    raw = (plain or "").encode("utf-8")
    if _HAS_DPAPI:
        try:
            blob = _dpapi(True, raw)
            return DPAPI_PREFIX + base64.b64encode(blob).decode("ascii")
        except OSError:
            pass
    return B64_PREFIX + base64.b64encode(raw).decode("ascii")


def reveal_secret(token: str) -> str:
    """Decrypt a token produced by :func:`protect_secret`.

    Unprefixed values are treated as legacy plaintext so hand-written configs
    keep working.
    """
    if not token:
        return ""
    if token.startswith(DPAPI_PREFIX):
        if not _HAS_DPAPI:
            raise SecretError("该凭据由 Windows DPAPI 加密，当前平台无法解密。")
        try:
            blob = base64.b64decode(token[len(DPAPI_PREFIX):])
            return _dpapi(False, blob).decode("utf-8")
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            raise SecretError(
                "凭据无法解密：它可能是在另一台计算机或另一个 Windows 安全上下文中加密的，请在账户设置中重新填写密码。"
            ) from exc
    if token.startswith(B64_PREFIX):
        try:
            return base64.b64decode(token[len(B64_PREFIX):]).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise SecretError("凭据无法解码，请重新填写密码。") from exc
    return token


def protection_kind() -> str:
    return "windows-dpapi-machine" if _HAS_DPAPI else "base64-fallback"
