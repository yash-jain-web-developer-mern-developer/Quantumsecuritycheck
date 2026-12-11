import pytest
from app.security import InvalidDomain, normalize_domain, resolve_public
from app.scoring import evaluate_endpoint, grade_for, summarize
from app.scanner import classify_group, _parse_s_client
from app.cbom import build_cbom
from app.remediation import build_remediations


def ep(host="a.example.com", tls="1.3", group="X25519MLKEM768", key=("ECDSA secp256r1", "ECDSA", 256), platform="cloudflare", **kw):
    return {
        "hostname": host, "reachable": True, "tls_version": tls, "cipher": "TLS_AES_256_GCM_SHA384",
        "key_exchange": classify_group(group), "handshake_signature": "ecdsa_secp256r1_sha256",
        "certificate": {"key_algorithm": key[0], "key_type": key[1], "key_size": key[2], "expired": False,
                        "days_remaining": 200, "signature_algorithm": "ecdsa-with-SHA256", "pq_signature": False,
                        "subject": f"CN={host}", "issuer": "CN=Test CA", "not_before": "2026-01-01T00:00:00+00:00",
                        "not_after": "2027-01-01T00:00:00+00:00", "sans": []},
        "server": {"platform": platform, "label": platform.title(), "server_header": None, "evidence": []},
        "pqc_hello_intolerant": False, **kw,
    }


@pytest.mark.parametrize("raw,out", [
    ("https://WWW.Example.com/path?q=1", "example.com"),
    ("example.com:443", "example.com"),
    ("sub.example.co.uk.", "sub.example.co.uk"),
])
def test_normalize_ok(raw, out):
    assert normalize_domain(raw) == out


@pytest.mark.parametrize("raw", ["", "localhost", "127.0.0.1", "10.0.0.1", "[::1]", "a b.com", "foo.internal", "http://169.254.169.254/"])
def test_normalize_rejects(raw):
    with pytest.raises(InvalidDomain):
        normalize_domain(raw)


def test_ssrf_guard_blocks_loopback():
    assert resolve_public("localhost") == []


def test_scoring_bands():
    good = evaluate_endpoint(ep())
    assert good["score"] == 85 and good["risk_level"] == "medium" and grade_for(85) == "B"
    classical = evaluate_endpoint(ep(group="X25519"))
    assert classical["score"] == 50 and classical["risk_level"] == "high"
    legacy = evaluate_endpoint(ep(tls="1.2", group="secp256r1"))
    assert legacy["risk_level"] == "critical" and legacy["score"] <= 40
    pq = ep(key=("ML-DSA-65", "PQC", None)); pq["certificate"]["pq_signature"] = True
    assert evaluate_endpoint(pq)["score"] == 100 and grade_for(100) == "A"


def test_tls12_is_critical_even_with_everything_else_good():
    assert evaluate_endpoint(ep(tls="1.2"))["risk_level"] == "critical"


def test_group_classification():
    assert classify_group("X25519MLKEM768") == {"group": "X25519MLKEM768", "pqc": True, "hybrid": True}
    assert classify_group("SecP256r1MLKEM768")["pqc"]
    assert not classify_group("X25519")["pqc"]
    assert not classify_group(None)["pqc"]


def test_parse_s_client_pqc():
    out = ("Negotiated TLS1.3 group: X25519MLKEM768\nNew, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384\n"
           "Protocol: TLSv1.3\n")
    p = _parse_s_client(out)
    assert p["group"] == "X25519MLKEM768" and p["tls_version"] == "1.3"


def test_parse_s_client_tls12_ecdh():
    out = "New, TLSv1.2, Cipher is ECDHE-RSA-AES256-GCM-SHA384\nProtocol: TLSv1.2\nPeer Temp Key: ECDH, prime256v1, 256 bits\n"
    p = _parse_s_client(out)
    assert p["group"] == "secp256r1" and p["tls_version"] == "1.2"


def test_parse_failed_handshake():
    assert _parse_s_client("New, (NONE), Cipher is (NONE)\n") is None
    assert _parse_s_client("") is None


def _result():
    eps = [evaluate_endpoint(e) for e in [ep("example.com"), ep("b.example.com", group="X25519", platform="nginx"),
                                         ep("c.example.com", tls="1.2", group="secp256r1", platform="apache")]]
    return {"domain": "example.com", "scanned_at": "2026-12-11T00:00:00+00:00", "endpoints": eps,
            "summary": summarize(eps), "discovery": {"source": "crt.sh"}, "remediations": build_remediations(eps)}


def test_cbom_shape_and_schema():
    doc = build_cbom(_result(), "scan123")
    assert doc["bomFormat"] == "CycloneDX" and doc["specVersion"] == "1.6"
    assert all(c["type"] == "cryptographic-asset" for c in doc["components"])
    kinds = {c["cryptoProperties"]["assetType"] for c in doc["components"]}
    assert {"algorithm", "certificate", "protocol", "related-crypto-material"} <= kinds
    refs = {c["bom-ref"] for c in doc["components"]}
    for d in doc["dependencies"]:
        assert d["ref"] in refs and set(d["dependsOn"]) <= refs
    try:
        import json
        from cyclonedx.schema import SchemaVersion
        from cyclonedx.validation.json import JsonStrictValidator
    except ImportError:
        return
    assert JsonStrictValidator(SchemaVersion.V1_6).validate_str(json.dumps(doc)) is None


def test_remediation_mapping():
    ids = {r["id"] for r in _result()["remediations"]}
    assert "pqc-kex-nginx" in ids and "tls13-apache" in ids and "cert-pq-migration" in ids


def test_redaction_never_leaks_locked_hosts():
    from app import config
    from app.main import redact
    r = _result()
    r["endpoints"] += [ep(f"secret{i}.example.com") for i in range(6)]
    for e in r["endpoints"][3:]:
        evaluate_endpoint(e)
    red = redact(r)
    blob = str(red)
    assert len([e for e in red["endpoints"] if not e.get("locked")]) == config.FREE_ENDPOINTS
    assert not any(f"secret{i}.example.com" in blob for i in range(1, 6))
    assert all(not i["snippets"] for i in red["remediations"])
