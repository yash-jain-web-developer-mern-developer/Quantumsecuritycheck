"""Quantum-readiness scoring. Every endpoint starts at 100; findings deduct."""

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def grade_for(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 65:
        return "C"
    if score >= 45:
        return "D"
    return "F"


def evaluate_endpoint(ep: dict) -> dict:
    """Mutates ep with score, risk_level, findings."""
    findings: list[dict] = []
    if not ep.get("reachable"):
        ep.update(score=None, risk_level="unreachable", findings=[])
        return ep

    def add(fid, sev, title, detail, pts):
        findings.append({"id": fid, "severity": sev, "title": title, "detail": detail, "points": pts})

    # --- TLS protocol version
    ver = ep.get("tls_version") or ""
    if ver != "1.3":
        add("TLS_LEGACY", "critical", f"TLS {ver} negotiated",
            "TLS 1.2 and older cannot negotiate post-quantum key exchange and are deprecated. "
            "Traffic captured today can be decrypted later by a quantum computer.",
            45 if ver in ("1.1", "1.0") else 30)

    # --- Key exchange
    kx = ep.get("key_exchange") or {}
    if kx.get("pqc"):
        pass
    else:
        add("KEX_CLASSICAL", "high", f"Classical key exchange ({kx.get('group') or 'unknown'})",
            "No post-quantum hybrid key exchange (X25519MLKEM768 / SecP256r1MLKEM768). Recorded traffic is "
            "exposed to 'harvest now, decrypt later' attacks.", 35)

    # --- Certificate
    cert = ep.get("certificate") or {}
    kt = cert.get("key_type")
    if cert.get("expired"):
        add("CERT_EXPIRED", "critical", "Certificate expired", f"Expired {cert.get('not_after', '')[:10]}.", 20)
    elif cert.get("days_remaining") is not None and cert["days_remaining"] < 30:
        add("CERT_EXPIRING", "medium", f"Certificate expires in {cert['days_remaining']} days",
            "Renew before expiry.", 5)
    if kt == "RSA" and (cert.get("key_size") or 0) < 2048:
        add("CERT_RSA_WEAK", "critical", f"Weak RSA key ({cert.get('key_size')} bit)",
            "RSA keys under 2048 bits are breakable with classical computers today.", 35)
    elif kt == "DSA":
        add("CERT_DSA", "critical", "DSA certificate key", "DSA is obsolete and quantum-vulnerable.", 35)
    elif kt in ("RSA", "ECDSA", "EdDSA"):
        add("CERT_QUANTUM_VULNERABLE", "medium",
            f"Quantum-vulnerable certificate signature ({cert.get('key_algorithm')})",
            "RSA/ECDSA/EdDSA are broken by Shor's algorithm. Publicly trusted ML-DSA/SLH-DSA certificates are "
            "not yet widely issued, so this is a migration-planning item rather than an immediate fix.",
            20 if kt == "RSA" else 15)
    sigalg = (cert.get("signature_algorithm") or "").lower()
    if "sha1" in sigalg or "md5" in sigalg:
        add("SIG_WEAK_HASH", "high", f"Weak signature hash ({cert.get('signature_algorithm')})",
            "SHA-1/MD5 certificate signatures are no longer trusted.", 10)

    if ep.get("pqc_hello_intolerant"):
        add("PQC_HELLO_INTOLERANT", "medium", "Server/middlebox rejects PQC ClientHello",
            "The handshake failed when offering hybrid PQC groups but worked with classical groups only. Some "
            "clients (recent Chrome/Firefox/Safari) will hit the same problem.", 5)

    score = max(0, 100 - sum(f["points"] for f in findings))
    sevs = {f["severity"] for f in findings}
    if "critical" in sevs:
        risk = "critical"
    elif "high" in sevs:
        risk = "high"
    elif sevs - {"info"}:
        risk = "medium"
    else:
        risk = "low"
    ep.update(score=score, risk_level=risk, findings=findings)
    return ep


def summarize(endpoints: list[dict]) -> dict:
    reachable = [e for e in endpoints if e.get("reachable")]
    if not reachable:
        return {"score": None, "grade": None, "reachable": 0, "total": len(endpoints)}
    # Root domain counts double: it's the primary attack surface.
    num = den = 0
    for i, e in enumerate(reachable):
        w = 2 if e["hostname"] == endpoints[0]["hostname"] else 1
        num += e["score"] * w
        den += w
    score = round(num / den)
    risk_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for e in reachable:
        risk_counts[e["risk_level"]] += 1
    return {
        "score": score,
        "grade": grade_for(score),
        "total": len(endpoints),
        "reachable": len(reachable),
        "unreachable": len(endpoints) - len(reachable),
        "pqc_key_exchange": sum(1 for e in reachable if e["key_exchange"]["pqc"]),
        "tls13": sum(1 for e in reachable if e["tls_version"] == "1.3"),
        "pq_certificates": sum(1 for e in reachable if (e.get("certificate") or {}).get("pq_signature")),
        "risk_counts": risk_counts,
    }
