"""Optional network lookup for a sender's domain: how old it is and whether it exists.

Only the domain name is used (never the email text). Every failure returns "unknown" instead of an error,
so being offline can never make an email look worse than it is.
"""
import re
import socket
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

_DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


@dataclass
class DomainInfo:
    age_days: int | None = None
    resolves: bool | None = None


def valid_domain(domain: str) -> bool:
    return bool(_DOMAIN_RE.match(domain))


def _internet_works() -> bool:
    try:
        socket.getaddrinfo("example.com", None)
        return True
    except OSError:
        return False


def lookup_domain(domain: str, timeout: float = 4.0) -> DomainInfo:
    info = DomainInfo()
    domain = domain.strip().lower()
    if not valid_domain(domain):
        return info

    # A name that does not resolve only means something if the internet itself is working.
    if _internet_works():
        try:
            socket.getaddrinfo(domain, None)
            info.resolves = True
        except socket.gaierror:
            info.resolves = False
        except OSError:
            info.resolves = None

    try:
        response = httpx.get(f"https://rdap.org/domain/{domain}", timeout=timeout, follow_redirects=True)
        if response.status_code == 200:
            for event in response.json().get("events", []):
                if event.get("eventAction") == "registration":
                    registered = datetime.fromisoformat(str(event["eventDate"]).replace("Z", "+00:00"))
                    if registered.tzinfo is None:
                        registered = registered.replace(tzinfo=timezone.utc)
                    info.age_days = max(0, (datetime.now(timezone.utc) - registered).days)
                    break
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return info
