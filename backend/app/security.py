"""Input validation, SSRF guard and a small in-memory rate limiter."""
import ipaddress
import re
import socket
import threading
import time
from collections import defaultdict, deque

_HOST_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)([a-z0-9-]{1,63}(?<!-)\.)+[a-z]{2,63}$"
)


class InvalidDomain(ValueError):
    pass


def normalize_domain(raw: str) -> str:
    d = (raw or "").strip().lower()
    d = re.sub(r"^[a-z][a-z0-9+.-]*://", "", d)  # strip scheme
    d = d.split("/")[0].split("?")[0].split("#")[0]
    d = d.split("@")[-1]  # strip userinfo
    if d.startswith("["):
        raise InvalidDomain("IP addresses are not supported - enter a domain name.")
    d = d.split(":")[0].rstrip(".")
    if d.startswith("www."):
        d = d[4:]
    if not _HOST_RE.match(d):
        raise InvalidDomain("Enter a valid domain such as example.com")
    try:
        ipaddress.ip_address(d)
        raise InvalidDomain("IP addresses are not supported - enter a domain name.")
    except ValueError as e:
        if isinstance(e, InvalidDomain):
            raise
    if d.endswith((".local", ".internal", ".localhost", ".test", ".invalid", ".example")):
        raise InvalidDomain("That domain is not publicly resolvable.")
    return d


def valid_hostname(h: str) -> bool:
    return bool(_HOST_RE.match(h))


def resolve_public(host: str) -> list[str]:
    """Resolve host; return public IPs only. Empty list if none/unsafe.

    All returned addresses are global unicast. We connect to these pinned IPs
    (never re-resolving) so DNS rebinding cannot redirect us inside.
    """
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return []
    ips: list[str] = []
    for fam, _, _, _, sa in infos:
        ip = sa[0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if not addr.is_global or addr.is_multicast:
            return []  # any non-public answer => refuse the host entirely
        if ip not in ips:
            ips.append(ip)
    # prefer IPv4 (more reliably routable from hosting providers)
    ips.sort(key=lambda x: ":" in x)
    return ips


class RateLimiter:
    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True
