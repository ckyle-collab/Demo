"""Poll TLS endpoints and emit certificate expiry events for ansible-rulebook."""

from __future__ import annotations

import asyncio
import socket
import ssl
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

DOCUMENTATION = r"""
---
short_description: Poll TLS endpoints and report days until certificate expiration.
description:
  - Scraper-style event source that connects to each endpoint, reads the peer
    certificate, and enqueues events for certificates within warn_days of expiry.
options:
  endpoints:
    description:
      - Hosts or URLs to check. Each item may be a string (hostname or https URL)
        or a mapping with host and optional port (default 443).
    type: list
    elements: raw
    required: true
  delay:
    description:
      - Seconds to wait between full scan cycles.
    type: int
    default: 86400
  warn_days:
    description:
      - Only emit events when days until expiration is less than or equal to this value.
    type: int
    default: 30
  timeout:
    description:
      - TCP connection timeout in seconds.
    type: int
    default: 30
"""

EXAMPLES = r"""
- cert_expiry_check:
    endpoints:
      - host: ansible.com
        port: 443
      - https://github.com
    delay: 3600
    warn_days: 30
"""


def _parse_endpoint(entry: str | dict[str, Any]) -> tuple[str, int, str]:
    if isinstance(entry, str):
        if "://" in entry:
            parsed = urlparse(entry)
            host = parsed.hostname or entry
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            url = entry if entry.startswith("http") else f"https://{host}:{port}"
        else:
            host, port, url = entry, 443, f"https://{entry}"
        return host, port, url
    host = str(entry["host"])
    port = int(entry.get("port", 443))
    return host, port, f"https://{host}:{port}"


def _subject_cn(cert: dict[str, Any]) -> str:
    for item in cert.get("subject", ()):
        for key, value in item:
            if key == "commonName":
                return value
    return ""


def _fetch_cert(hostname: str, port: int, timeout: int) -> dict[str, Any]:
    context = ssl.create_default_context()
    with socket.create_connection((hostname, port), timeout=timeout) as raw:
        with context.wrap_socket(raw, server_hostname=hostname) as tls:
            return tls.getpeercert()


def _days_until(not_after: str) -> int:
    expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
    delta = expires - datetime.now(UTC)
    return max(0, delta.days)


async def main(queue: asyncio.Queue[Any], args: dict[str, Any]) -> None:
    """Poll endpoints and enqueue cert_expiring events."""
    raw_endpoints = args.get("endpoints") or []
    delay = int(args.get("delay", 86400))
    warn_days = int(args.get("warn_days", 30))
    timeout = int(args.get("timeout", 30))

    if not raw_endpoints:
        return

    endpoints = [_parse_endpoint(item) for item in raw_endpoints]
    loop = asyncio.get_running_loop()

    while True:
        for host, port, url in endpoints:
            try:
                cert = await loop.run_in_executor(
                    None, _fetch_cert, host, port, timeout
                )
                not_after = cert["notAfter"]
                days_left = _days_until(not_after)
                if days_left > warn_days:
                    continue
                await queue.put(
                    {
                        "event_type": "cert_expiring",
                        "host": host,
                        "port": port,
                        "url": url,
                        "subject": _subject_cn(cert),
                        "days_left": days_left,
                        "not_after": not_after,
                    }
                )
            except (OSError, ssl.SSLError, KeyError, ValueError) as exc:
                await queue.put(
                    {
                        "event_type": "cert_check_failed",
                        "host": host,
                        "port": port,
                        "url": url,
                        "error": str(exc),
                    }
                )
        await asyncio.sleep(delay)


if __name__ == "__main__":
    class MockQueue(asyncio.Queue[Any]):
        async def put(self: "MockQueue", event: dict[str, Any]) -> None:
            print(event)  # noqa: T201

    asyncio.run(
        main(
            MockQueue(),
            {
                "endpoints": ["github.com"],
                "delay": 1,
                "warn_days": 90,
            },
        )
    )