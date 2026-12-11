"""Subdomain discovery (Certificate Transparency) and TLS / PQC inspection."""
import os
import re
import shutil
import socket
import ssl
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import httpx
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed448, ed25519, rsa

from . import config
from .security import resolve_public, valid_hostname

OPENSSL = config.OPENSSL_BIN or shutil.which("openssl") or "openssl"

# Offer hybrid PQC first; servers that don't support it fall back to classical.
PQC_GROUPS = "X25519MLKEM768:SecP256r1MLKEM768:SecP384r1MLKEM1024:X25519:secp256r1:secp384r1"
CLASSICAL_GROUPS = "X25519:secp256r1:secp384r1"
UA = "PQCReadinessScanner/1.0"

CURVE_ALIASES = {
    "prime256v1": "secp256r1",
    "p-256": "secp256r1",
    "secp256r1": "secp256r1",
    "secp384r1": "secp384r1",
    "p-384": "secp384r1",
    "secp521r1": "secp521r1",
    "p-521": "secp521r1",
    "x25519": "X25519",
    "x448": "X448",
}

# NIST FIPS 204 / 205 signature OIDs (public keys of these types may not be
# parseable by older `cryptography` builds, so we recognise them by OID).
PQ_SIG_OIDS = {
    "2.16.840.1.101.3.4.3.17": "ML-DSA-44",
    "2.16.840.1.101.3.4.3.18": "ML-DSA-65",
    "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
    "2.16.840.1.101.3.4.3.20": "SLH-DSA-SHA2-128s",
    "2.16.840.1.101.3.4.3.21": "SLH-DSA-SHA2-128f",
    "2.16.840.1.101.3.4.3.22": "SLH-DSA-SHA2-192s",
    "2.16.840.1.101.3.4.3.23": "SLH-DSA-SHA2-192f",
    "2.16.840.1.101.3.4.3.24": "SLH-DSA-SHA2-256s",
    "2.16.840.1.101.3.4.3.25": "SLH-DSA-SHA2-256f",
    "2.16.840.1.101.3.4.3.26": "SLH-DSA-SHAKE-128s",
    "2.16.840.1.101.3.4.3.27": "SLH-DSA-SHAKE-128f",
    "2.16.840.1.101.3.4.3.28": "SLH-DSA-SHAKE-192s",
    "2.16.840.1.101.3.4.3.29": "SLH-DSA-SHAKE-192f",
    "2.16.840.1.101.3.4.3.30": "SLH-DSA-SHAKE-256s",
    "2.16.840.1.101.3.4.3.31": "SLH-DSA-SHAKE-256f",
}


# --------------------------------------------------------------------------
# Discovery
# --------------------------------------------------------------------------
def _crtsh(domain: str) -> set[str]:
    url = "https://crt.sh/"
    params = {"q": f"%.{domain}", "output": "json", "exclude": "expired", "deduplicate": "Y"}
    last = None
    for attempt in range(2):
        try:
            r = httpx.get(url, params=params, timeout=45, headers={"User-Agent": UA})
            if r.status_code == 200:
                names: set[str] = set()
                for row in r.json():
                    for n in str(row.get("name_value", "")).split("\n"):
                        names.add(n)
                return names
            last = f"crt.sh HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001 - network/JSON errors all mean "try again"
            last = f"crt.sh {type(e).__name__}"
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(last or "crt.sh failed")


def _certspotter(domain: str) -> set[str]:
    r = httpx.get(
        "https://api.certspotter.com/v1/issuances",
        params={"domain": domain, "include_subdomains": "true", "expand": "dns_names"},
        timeout=30,
        headers={"User-Agent": UA},
    )
    r.raise_for_status()
    names: set[str] = set()
    for row in r.json():
        names.update(row.get("dns_names", []))
    return names


def discover_hosts(domain: str) -> tuple[list[str], dict]:
    """Returns (candidate hostnames incl. root, discovery metadata)."""
    meta = {"source": "none", "warnings": []}
    raw: set[str] = set()
    # crt.sh is the primary source but is slow/flaky; query certspotter in
    # parallel and merge whatever answers inside the deadline.
    ex = ThreadPoolExecutor(max_workers=2)
    futs = {ex.submit(_crtsh, domain): "crt.sh", ex.submit(_certspotter, domain): "certspotter"}
    sources: list[str] = []
    failures: list[str] = []
    deadline = time.time() + 30
    pending = set(futs)
    while pending and time.time() < deadline:
        done = {f for f in pending if f.done()}
        for f in done:
            pending.discard(f)
            try:
                raw |= f.result()
                sources.append(futs[f])
            except Exception as e:  # noqa: BLE001
                failures.append(f"{futs[f]} lookup failed: {e}")
        if sources and (len(sources) == 2 or time.time() > deadline - 20):
            break  # have data; don't wait the full deadline for the slower source
        time.sleep(0.2)
    for f in pending:
        f.cancel()
        failures.append(f"{futs[f]} timed out")
    ex.shutdown(wait=False, cancel_futures=True)
    if sources:
        meta["source"] = "+".join(sources)  # a slower/failed second source is not worth alarming the user about
    else:
        meta["warnings"] += failures
        meta["warnings"].append("No Certificate Transparency source answered. Only the root domain (and www) were scanned.")

    hosts: set[str] = set()
    for n in raw:
        n = n.strip().lower().lstrip("*.").rstrip(".")
        if (n == domain or n.endswith("." + domain)) and valid_hostname(n):
            hosts.add(n)
    hosts.discard(domain)
    hosts.add(f"www.{domain}")  # near-universal; dropped later if it doesn't resolve
    # shallow names first (more likely to be primary properties), then alpha
    ordered = sorted(hosts, key=lambda h: (h.count("."), h))
    meta["ct_names_found"] = len(hosts)
    return [domain] + ordered, meta


def filter_resolvable(hosts: list[str]) -> list[str]:
    """Keep hosts that resolve to public IPs. Root stays first."""
    alive: dict[str, bool] = {}
    with ThreadPoolExecutor(max_workers=24) as ex:
        futs = {ex.submit(resolve_public, h): h for h in hosts[:150]}
        for f in as_completed(futs):
            alive[futs[f]] = bool(f.result())
    return [h for h in hosts if alive.get(h)]


# --------------------------------------------------------------------------
# TLS inspection
# --------------------------------------------------------------------------
def _run_s_client(ip: str, host: str, groups: str, timeout: int = 12) -> tuple[str, str]:
    cmd = [
        OPENSSL, "s_client",
        "-connect", f"[{ip}]:443" if ":" in ip else f"{ip}:443",
        "-servername", host,
        "-groups", groups,
        "-showcerts",
    ]
    try:
        p = subprocess.run(
            cmd, input=b"", capture_output=True, timeout=timeout,
        )
        return p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return "", "timeout"


def _norm_group(raw: str) -> str:
    return CURVE_ALIASES.get(raw.strip().lower(), raw.strip())


def classify_group(name: str | None) -> dict:
    if not name:
        return {"group": None, "pqc": False, "hybrid": False}
    u = name.upper()
    pq = "MLKEM" in u or "KYBER" in u
    hybrid = pq and any(c in u for c in ("X25519", "SECP256R1", "SECP384R1", "X448"))
    return {"group": name, "pqc": pq, "hybrid": hybrid}


def _parse_s_client(out: str) -> dict | None:
    if not out or "Cipher is (NONE)" in out and "Protocol" not in out:
        return None
    m_proto = re.search(r"^Protocol\s*:\s*(\S+)", out, re.M)
    m_cipher = re.search(r"New, \S+, Cipher is (\S+)", out)
    if not m_proto or not m_cipher or m_cipher.group(1) == "(NONE)":
        return None
    proto = m_proto.group(1)  # TLSv1.3 / TLSv1.2
    version = proto.replace("TLSv", "")
    cipher = m_cipher.group(1)

    group = None
    m = re.search(r"Negotiated TLS1\.3 group:\s*(\S+)", out)
    if m:
        group = m.group(1)
    else:
        m = re.search(r"^Peer Temp Key:\s*(.+)$", out, re.M)
        if m:
            parts = [x.strip() for x in m.group(1).split(",")]
            if parts[0] in ("X25519", "X448"):
                group = parts[0]
            elif parts[0] == "ECDH" and len(parts) > 1:
                group = _norm_group(parts[1])
            elif parts[0] == "DH":
                group = "DHE-" + parts[1].split()[0] if len(parts) > 1 else "DHE"
            else:
                group = _norm_group(parts[0])
        elif version != "1.3":
            group = "RSA (static key exchange)"
    sig = re.search(r"^Peer signature type:\s*(\S+)", out, re.M)
    pem = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", out, re.S)
    pkey_line = re.search(r"a:PKEY:\s*(.+?);\s*sigalg:\s*(.+)", out)
    return {
        "tls_version": version,
        "cipher": cipher,
        "group": group,
        "handshake_signature": sig.group(1) if sig else None,
        "pem": pem.group(0) if pem else None,
        "pkey_line": (pkey_line.group(1).strip(), pkey_line.group(2).strip()) if pkey_line else None,
    }


def parse_certificate(pem: str | None, pkey_line) -> dict:
    cert_info: dict = {
        "subject": None, "issuer": None, "not_before": None, "not_after": None,
        "days_remaining": None, "expired": None, "key_algorithm": None,
        "key_type": None, "key_size": None, "signature_algorithm": None,
        "pq_signature": False, "sans": [],
    }
    if pem:
        try:
            cert = x509.load_pem_x509_certificate(pem.encode())
            cert_info["subject"] = cert.subject.rfc4514_string()
            cert_info["issuer"] = cert.issuer.rfc4514_string()
            nb = getattr(cert, "not_valid_before_utc", None) or cert.not_valid_before.replace(tzinfo=timezone.utc)
            na = getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            cert_info["not_before"] = nb.isoformat()
            cert_info["not_after"] = na.isoformat()
            cert_info["days_remaining"] = (na - now).days
            cert_info["expired"] = na < now
            oid = cert.signature_algorithm_oid.dotted_string
            cert_info["signature_algorithm"] = PQ_SIG_OIDS.get(oid) or cert.signature_algorithm_oid._name
            try:
                san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
                cert_info["sans"] = san.value.get_values_for_type(x509.DNSName)[:25]
            except x509.ExtensionNotFound:
                pass
            if oid in PQ_SIG_OIDS:
                cert_info.update(key_algorithm=PQ_SIG_OIDS[oid], key_type="PQC", pq_signature=True)
            else:
                try:
                    pk = cert.public_key()
                    if isinstance(pk, rsa.RSAPublicKey):
                        cert_info.update(key_type="RSA", key_size=pk.key_size, key_algorithm=f"RSA-{pk.key_size}")
                    elif isinstance(pk, ec.EllipticCurvePublicKey):
                        cert_info.update(
                            key_type="ECDSA", key_size=pk.curve.key_size,
                            key_algorithm=f"ECDSA {_norm_group(pk.curve.name)}",
                        )
                    elif isinstance(pk, ed25519.Ed25519PublicKey):
                        cert_info.update(key_type="EdDSA", key_size=256, key_algorithm="Ed25519")
                    elif isinstance(pk, ed448.Ed448PublicKey):
                        cert_info.update(key_type="EdDSA", key_size=448, key_algorithm="Ed448")
                    elif isinstance(pk, dsa.DSAPublicKey):
                        cert_info.update(key_type="DSA", key_size=pk.key_size, key_algorithm=f"DSA-{pk.key_size}")
                except Exception:  # noqa: BLE001 - unknown key type (e.g. new PQ algs)
                    pass
        except Exception:  # noqa: BLE001
            pass
    if not cert_info["key_algorithm"] and pkey_line:
        desc = pkey_line[0]
        up = desc.upper()
        if "ML-DSA" in up or "SLH-DSA" in up:
            cert_info.update(key_algorithm=desc.split(",")[0].strip(), key_type="PQC", pq_signature=True)
        else:
            cert_info["key_algorithm"] = desc
            cert_info["key_type"] = "RSA" if up.startswith("RSA") else "ECDSA" if up.startswith("EC") else "Unknown"
    return cert_info


def fetch_http_headers(ip: str, host: str, timeout: float = 7.0) -> dict:
    """Minimal HTTPS GET pinned to the vetted IP; returns lower-cased headers."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((ip, 443), timeout=timeout) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                t.settimeout(timeout)
                t.sendall(
                    f"GET / HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {UA}\r\n"
                    f"Accept: */*\r\nConnection: close\r\n\r\n".encode()
                )
                buf = b""
                while b"\r\n\r\n" not in buf and len(buf) < 32768:
                    chunk = t.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
    except Exception:  # noqa: BLE001
        return {}
    head = buf.split(b"\r\n\r\n")[0].decode("latin-1", "replace").split("\r\n")
    headers: dict[str, str] = {}
    for line in head[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers.setdefault(k.strip().lower(), v.strip())
    if head and head[0].startswith("HTTP/"):
        headers[":status"] = head[0]
    return headers


def detect_platform(h: dict) -> dict:
    server = h.get("server", "")
    sl = server.lower()
    ev: list[str] = []
    plat, label = "unknown", "Unknown"
    if "cf-ray" in h or sl == "cloudflare":
        plat, label = "cloudflare", "Cloudflare"
        ev = ["CF-Ray"] if "cf-ray" in h else ["Server: cloudflare"]
    elif "x-amz-cf-id" in h or "cloudfront" in h.get("via", "").lower() or "cloudfront" in h.get("x-cache", "").lower():
        plat, label, ev = "cloudfront", "AWS CloudFront", ["X-Amz-Cf-Id / Via"]
    elif sl.startswith("awselb"):
        plat, label, ev = "aws_elb", "AWS Load Balancer", [f"Server: {server}"]
    elif "x-vercel-id" in h or sl == "vercel":
        plat, label, ev = "vercel", "Vercel", ["X-Vercel-Id"]
    elif "x-azure-ref" in h:
        plat, label, ev = "azure", "Azure Front Door", ["X-Azure-Ref"]
    elif "akamai" in sl or "x-akamai-transformed" in h:
        plat, label, ev = "akamai", "Akamai", ["Akamai headers"]
    elif "x-fastly-request-id" in h or "fastly" in h.get("x-served-by", "").lower() or "fastly" in h.get("via", "").lower():
        plat, label, ev = "fastly", "Fastly", ["Fastly headers"]
    elif "nginx" in sl:
        plat, label, ev = "nginx", "Nginx", [f"Server: {server}"]
    elif "apache" in sl:
        plat, label, ev = "apache", "Apache", [f"Server: {server}"]
    elif "microsoft-iis" in sl:
        plat, label, ev = "iis", "Microsoft IIS", [f"Server: {server}"]
    elif "litespeed" in sl:
        plat, label, ev = "litespeed", "LiteSpeed", [f"Server: {server}"]
    elif server:
        plat, label, ev = "other", server[:40], [f"Server: {server}"]
    return {"platform": plat, "label": label, "server_header": server or None, "evidence": ev}


def scan_host(host: str) -> dict:
    ep: dict = {
        "hostname": host, "ip": None, "reachable": False, "error": None,
        "tls_version": None, "cipher": None,
        "key_exchange": {"group": None, "pqc": False, "hybrid": False},
        "handshake_signature": None, "certificate": None,
        "server": {"platform": "unknown", "label": "Unknown", "server_header": None, "evidence": []},
        "pqc_hello_intolerant": False,
    }
    ips = resolve_public(host)
    if not ips:
        ep["error"] = "Host did not resolve to a public IP address."
        return ep
    ip = ips[0]
    ep["ip"] = ip

    out, err = _run_s_client(ip, host, PQC_GROUPS, timeout=10)
    parsed = _parse_s_client(out)
    if not parsed:
        # Some servers/middleboxes choke on (or silently drop) the larger PQC ClientHello.
        out2, err2 = _run_s_client(ip, host, CLASSICAL_GROUPS, timeout=7)
        parsed2 = _parse_s_client(out2)
        if parsed2:
            parsed, ep["pqc_hello_intolerant"] = parsed2, True
        else:
            err = err2 if err2 == "timeout" or not err else err
    if not parsed:
        tail = (err or out).strip().splitlines()
        reason = "TLS handshake timed out." if err == "timeout" else (
            "No TLS service on port 443 (connection refused or handshake failed)."
        )
        if tail and "timeout" not in reason and ("refused" in (err or "").lower()):
            reason = "Connection refused on port 443."
        ep["error"] = reason
        return ep

    ep["reachable"] = True
    ep["tls_version"] = parsed["tls_version"]
    ep["cipher"] = parsed["cipher"]
    ep["key_exchange"] = classify_group(parsed["group"])
    ep["handshake_signature"] = parsed["handshake_signature"]
    ep["certificate"] = parse_certificate(parsed["pem"], parsed["pkey_line"])
    ep["server"] = detect_platform(fetch_http_headers(ip, host))
    return ep


def scan_hosts(hosts: list[str], on_progress=None) -> list[dict]:
    results: dict[str, dict] = {}
    done = 0
    with ThreadPoolExecutor(max_workers=config.SCAN_WORKERS) as ex:
        futs = {ex.submit(scan_host, h): h for h in hosts}
        for f in as_completed(futs):
            h = futs[f]
            try:
                results[h] = f.result()
            except Exception as e:  # noqa: BLE001
                results[h] = {"hostname": h, "reachable": False, "error": f"Scanner error: {type(e).__name__}"}
            done += 1
            if on_progress:
                on_progress(done, len(hosts))
    return [results[h] for h in hosts]
