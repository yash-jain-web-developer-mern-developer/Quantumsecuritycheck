"""CycloneDX 1.6 Cryptographic Bill of Materials (CBOM) generator."""
import re
import uuid
from datetime import datetime, timezone

# (classicalSecurityLevel, nistQuantumSecurityLevel) - 0 means no quantum security
GROUP_PROPS = {
    "X25519MLKEM768": ("kem", 128, 3, ["keygen", "encapsulate", "decapsulate"]),
    "SECP256R1MLKEM768": ("kem", 128, 3, ["keygen", "encapsulate", "decapsulate"]),
    "SECP384R1MLKEM1024": ("kem", 192, 5, ["keygen", "encapsulate", "decapsulate"]),
    "X25519": ("key-agree", 128, 0, ["keygen", "keyderive"]),
    "X448": ("key-agree", 224, 0, ["keygen", "keyderive"]),
    "SECP256R1": ("key-agree", 128, 0, ["keygen", "keyderive"]),
    "SECP384R1": ("key-agree", 192, 0, ["keygen", "keyderive"]),
    "SECP521R1": ("key-agree", 256, 0, ["keygen", "keyderive"]),
}
PQ_SIG_LEVEL = {"ML-DSA-44": 2, "ML-DSA-65": 3, "ML-DSA-87": 5}


def _slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip("-").lower()


def _iso(s):
    return s  # already ISO-8601 with tz from the scanner


def build_cbom(result: dict, scan_id: str) -> dict:
    domain = result["domain"]
    components: list[dict] = []
    deps: list[dict] = []
    algo_refs: dict[str, str] = {}

    def add_algo(name: str, primitive: str, classical: int | None, quantum: int | None,
                 funcs: list[str] | None = None, param: str | None = None) -> str:
        ref = f"crypto/algorithm/{_slug(name)}"
        if ref in algo_refs:
            return ref
        props: dict = {"primitive": primitive}
        if param:
            props["parameterSetIdentifier"] = param
        if funcs:
            props["cryptoFunctions"] = funcs
        if classical is not None:
            props["classicalSecurityLevel"] = classical
        if quantum is not None:
            props["nistQuantumSecurityLevel"] = quantum
        components.append({
            "type": "cryptographic-asset", "bom-ref": ref, "name": name,
            "cryptoProperties": {"assetType": "algorithm", "algorithmProperties": props},
        })
        algo_refs[ref] = ref
        return ref

    for ep in result["endpoints"]:
        if not ep.get("reachable"):
            continue
        host = ep["hostname"]
        depends: list[str] = []

        # --- key exchange group
        kx = ep["key_exchange"]
        g = kx.get("group")
        kex_ref = None
        if g:
            prim, cl, q, fn = GROUP_PROPS.get(g.upper(), ("key-agree", None, 0, None))
            kex_ref = add_algo(g, prim, cl, q, fn)
            depends.append(kex_ref)

        # --- bulk cipher
        cipher = ep.get("cipher") or ""
        cipher_ref = None
        m = re.search(r"AES[_-]?(128|256)", cipher)
        if m:
            bits = m.group(1)
            mode = "gcm" if "GCM" in cipher else "cbc" if "CBC" in cipher else None
            cipher_ref = add_algo(
                f"AES-{bits}-{mode.upper()}" if mode else f"AES-{bits}", "ae" if mode == "gcm" else "block-cipher",
                int(bits), 1 if bits == "128" else 5, ["encrypt", "decrypt"], bits,
            )
        elif "CHACHA20" in cipher.upper():
            cipher_ref = add_algo("ChaCha20-Poly1305", "ae", 256, None, ["encrypt", "decrypt"])
        if cipher_ref:
            depends.append(cipher_ref)

        # --- certificate + public key + signature algorithm
        cert = ep.get("certificate") or {}
        cert_ref = None
        if cert.get("key_algorithm"):
            ka = cert["key_algorithm"]
            if cert.get("pq_signature"):
                key_algo = add_algo(ka, "signature", None, PQ_SIG_LEVEL.get(ka, 3), ["sign", "verify"])
            elif cert.get("key_type") == "RSA":
                size = cert.get("key_size") or 0
                key_algo = add_algo(ka, "signature", 112 if size <= 2048 else 128, 0, ["sign", "verify"], str(size))
            else:
                key_algo = add_algo(ka, "signature", (cert.get("key_size") or 256) // 2, 0, ["sign", "verify"])
            pk_ref = f"crypto/key/{_slug(host)}-public"
            components.append({
                "type": "cryptographic-asset", "bom-ref": pk_ref, "name": f"Public key ({host})",
                "cryptoProperties": {
                    "assetType": "related-crypto-material",
                    "relatedCryptoMaterialProperties": {
                        "type": "public-key", "algorithmRef": key_algo,
                        **({"size": cert["key_size"]} if cert.get("key_size") else {}),
                    },
                },
            })
            sig_name = cert.get("signature_algorithm") or ka
            sig_ref = add_algo(sig_name, "signature", None, 0 if not cert.get("pq_signature") else 3, ["sign", "verify"])
            cert_ref = f"crypto/certificate/{_slug(host)}"
            cp: dict = {
                "subjectName": cert.get("subject") or host,
                "issuerName": cert.get("issuer") or "unknown",
                "certificateFormat": "X.509",
                "signatureAlgorithmRef": sig_ref,
                "subjectPublicKeyRef": pk_ref,
            }
            if cert.get("not_before"):
                cp["notValidBefore"] = _iso(cert["not_before"])
            if cert.get("not_after"):
                cp["notValidAfter"] = _iso(cert["not_after"])
            components.append({
                "type": "cryptographic-asset", "bom-ref": cert_ref, "name": f"TLS certificate ({host})",
                "cryptoProperties": {"assetType": "certificate", "certificateProperties": cp},
                "properties": [{"name": "quantum-readiness:quantum-vulnerable", "value": str(not cert.get("pq_signature")).lower()}],
            })
            depends += [cert_ref, pk_ref, key_algo, sig_ref]

        # --- TLS protocol instance
        proto_ref = f"crypto/protocol/tls-{_slug(host)}"
        suite: dict = {"name": ep.get("cipher") or "unknown"}
        suite_algos = [r for r in (kex_ref, cipher_ref) if r]
        if suite_algos:
            suite["algorithms"] = suite_algos
        components.append({
            "type": "cryptographic-asset", "bom-ref": proto_ref, "name": f"TLS {ep['tls_version']} endpoint ({host}:443)",
            "cryptoProperties": {
                "assetType": "protocol",
                "protocolProperties": {"type": "tls", "version": ep["tls_version"], "cipherSuites": [suite]},
            },
            "properties": [
                {"name": "quantum-readiness:hostname", "value": host},
                {"name": "quantum-readiness:key-exchange-group", "value": g or "unknown"},
                {"name": "quantum-readiness:pqc-key-exchange", "value": str(bool(kx.get("pqc"))).lower()},
                {"name": "quantum-readiness:risk-level", "value": ep.get("risk_level", "unknown")},
                {"name": "quantum-readiness:endpoint-score", "value": str(ep.get("score"))},
                {"name": "server:platform", "value": ep["server"]["label"]},
            ],
        })
        deps.append({"ref": proto_ref, "dependsOn": sorted(set(depends))})

    s = result["summary"]
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'cbom:' + scan_id)}",
        "version": 1,
        "metadata": {
            "timestamp": result.get("scanned_at") or datetime.now(timezone.utc).isoformat(),
            "tools": {"components": [{"type": "application", "name": "PQC Readiness Scanner", "version": "1.0.0"}]},
            "component": {"type": "application", "bom-ref": "asset/domain", "name": domain},
            "properties": [
                {"name": "quantum-readiness:grade", "value": str(s["grade"])},
                {"name": "quantum-readiness:score", "value": str(s["score"])},
                {"name": "quantum-readiness:endpoints-scanned", "value": str(s["total"])},
                {"name": "quantum-readiness:discovery-source", "value": result["discovery"]["source"]},
            ],
        },
        "components": components,
        "dependencies": deps,
    }
