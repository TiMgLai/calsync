"""Lightweight CalDAV probing for connection tests and calendar discovery.

Synchronization itself is always performed by vdirsyncer; these helpers only
support the web UI (test credentials, list remote calendar collections).
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urljoin, urlparse

import httpx

from . import __version__
from .config import Account
from .errors import AccountTestError
from .secret_store import reveal_secret

DAV = "DAV:"
CALDAV = "urn:ietf:params:xml:ns:caldav"
APPLE = "http://apple.com/ns/ical/"

_PROPFIND_BASIC = (
    b'<?xml version="1.0" encoding="utf-8"?>'
    b'<d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/></d:prop></d:propfind>'
)
_PROPFIND_PRINCIPAL = (
    b'<?xml version="1.0" encoding="utf-8"?>'
    b'<d:propfind xmlns:d="DAV:"><d:prop><d:current-user-principal/></d:prop></d:propfind>'
)
_PROPFIND_HOME = (
    b'<?xml version="1.0" encoding="utf-8"?>'
    b'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
    b"<d:prop><c:calendar-home-set/></d:prop></d:propfind>"
)
_PROPFIND_CALENDARS = (
    b'<?xml version="1.0" encoding="utf-8"?>'
    b'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" '
    b'xmlns:a="http://apple.com/ns/ical/"><d:prop>'
    b"<d:resourcetype/><d:displayname/><c:calendar-description/>"
    b"<a:calendar-color/></d:prop></d:propfind>"
)


def _client(account: Account, ca_cert_path: str | None) -> httpx.Client:
    password = reveal_secret(account.password_enc)
    auth = (account.username, password) if (account.username or password) else None
    verify: bool | str = str(ca_cert_path) if ca_cert_path else True
    return httpx.Client(
        auth=auth,
        verify=verify,
        timeout=httpx.Timeout(20.0, connect=8.0),
        follow_redirects=True,
        headers={"User-Agent": f"CalSync/{__version__}"},
    )


def _http_error_message(status: int) -> str:
    if status in (401, 403):
        return f"认证失败或无权访问（HTTP {status}），请检查用户名、密码和日历 URL"
    if status == 404:
        return "地址不存在（HTTP 404），请检查 CalDAV 服务器或日历集合 URL"
    return f"服务器返回 HTTP {status}"


def test_connection(account: Account, ca_cert_path: str | None = None) -> dict:
    """PROPFIND Depth 0 against the account URL. Never raises for HTTP errors."""
    started = time.perf_counter()
    try:
        with _client(account, ca_cert_path) as client:
            resp = client.request(
                "PROPFIND", account.url,
                headers={"Depth": "0", "Content-Type": "application/xml; charset=utf-8"},
                content=_PROPFIND_BASIC,
            )
        latency = int((time.perf_counter() - started) * 1000)
        if resp.status_code in (200, 207):
            return {
                "ok": True, "status_code": resp.status_code, "latency_ms": latency,
                "message": "连接成功，服务器支持 WebDAV/CalDAV 访问",
            }
        return {
            "ok": False, "status_code": resp.status_code, "latency_ms": latency,
            "message": _http_error_message(resp.status_code),
        }
    except httpx.TimeoutException:
        return {
            "ok": False, "status_code": None,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": "连接超时，请检查服务器地址与网络",
        }
    except httpx.HTTPError as exc:
        return {
            "ok": False, "status_code": None,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": f"无法连接到服务器：{exc}",
        }
    except Exception as exc:  # noqa: BLE001 - e.g. secret decryption failure
        return {
            "ok": False, "status_code": None,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": f"连接测试失败：{exc}",
        }


def _propfind_xml(client: httpx.Client, url: str, depth: str, body: bytes) -> tuple[ET.Element, str]:
    resp = client.request(
        "PROPFIND", url,
        headers={"Depth": depth, "Content-Type": "application/xml; charset=utf-8"},
        content=body,
    )
    if resp.status_code not in (200, 207):
        raise AccountTestError(_http_error_message(resp.status_code))
    try:
        return ET.fromstring(resp.content), str(resp.url)
    except ET.ParseError as exc:
        raise AccountTestError("服务器返回的不是有效的 WebDAV XML") from exc


def _href(elem: ET.Element) -> str | None:
    node = elem.find(f".//{{{DAV}}}href")
    if node is None or not (node.text or "").strip():
        return None
    return node.text.strip()


def _normalize_color(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    if value.startswith("#") and len(value) in (7, 9):
        return value[:7].lower()
    return None


def discover_remote_calendars(account: Account, ca_cert_path: str | None = None) -> list[dict]:
    """Return CalDAV calendar collections under the account's calendar home."""
    try:
        with _client(account, ca_cert_path) as client:
            root, base = _propfind_xml(client, account.url, "0", _PROPFIND_PRINCIPAL)
            principal_href = _href(root.find(f".//{{{DAV}}}current-user-principal") or ET.Element("x"))
            principal = urljoin(base, principal_href) if principal_href else base

            root, base = _propfind_xml(client, principal, "0", _PROPFIND_HOME)
            home_node = root.find(f".//{{{CALDAV}}}calendar-home-set")
            home_href = _href(home_node) if home_node is not None else None
            home = urljoin(base, home_href) if home_href else principal

            root, base = _propfind_xml(client, home, "1", _PROPFIND_CALENDARS)
    except AccountTestError:
        raise
    except httpx.TimeoutException as exc:
        raise AccountTestError("读取远端日历时连接超时") from exc
    except httpx.HTTPError as exc:
        raise AccountTestError(f"读取远端日历失败：{exc}") from exc

    calendars: list[dict] = []
    seen: set[str] = set()
    for response in root.findall(f"{{{DAV}}}response"):
        href = _href(response)
        if not href:
            continue
        url = urljoin(base, href)
        props = None
        for propstat in response.findall(f"{{{DAV}}}propstat"):
            status = (propstat.findtext(f"{{{DAV}}}status") or "")
            if " 200 " in status or not status:
                props = propstat.find(f"{{{DAV}}}prop")
                if props is not None:
                    break
        if props is None:
            props = response.find(f"{{{DAV}}}propstat/{{{DAV}}}prop")
        if props is None:
            continue
        rtype = props.find(f"{{{DAV}}}resourcetype")
        if rtype is None or rtype.find(f"{{{CALDAV}}}calendar") is None:
            continue
        if url in seen:
            continue
        seen.add(url)
        display = (props.findtext(f"{{{DAV}}}displayname") or "").strip()
        path_name = unquote(urlparse(url).path.rstrip("/").rsplit("/", 1)[-1])
        calendars.append({
            "name": display or path_name or url,
            "url": url,
            "color": _normalize_color(props.findtext(f"{{{APPLE}}}calendar-color")),
            "description": (props.findtext(f"{{{CALDAV}}}calendar-description") or "").strip(),
        })
    calendars.sort(key=lambda c: (c["name"].lower(), c["url"]))
    return calendars
