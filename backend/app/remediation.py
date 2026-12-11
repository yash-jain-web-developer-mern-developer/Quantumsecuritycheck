"""Maps detected platform + findings to pre-written, copy-pasteable fixes."""
from .scoring import SEVERITY_ORDER

VERIFY = "openssl s_client -connect {host}:443 -servername {host} -groups X25519MLKEM768:X25519 </dev/null 2>&1 | grep -E 'Negotiated|Protocol'"

NGINX_PQC = """# /etc/nginx/nginx.conf  (inside the http {} or server {} block)
# Requires nginx built against OpenSSL 3.5+  ->  check with: nginx -V 2>&1 | grep -i openssl
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ecdh_curve X25519MLKEM768:X25519:secp384r1;
ssl_prefer_server_ciphers off;

# then:
#   nginx -t && systemctl reload nginx"""

APACHE_PQC = """# /etc/apache2/sites-enabled/your-site-ssl.conf  (or ssl.conf)
# Requires Apache httpd linked against OpenSSL 3.5+  ->  check with: apachectl -V; openssl version
SSLProtocol -all +TLSv1.2 +TLSv1.3
SSLOpenSSLConfCmd Groups X25519MLKEM768:X25519:secp384r1

# then:
#   apachectl configtest && systemctl reload apache2"""

CF_TLS13 = """# Cloudflare API: make sure TLS 1.3 is on and set a sane minimum version
curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/tls_1_3" \\
  -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json" \\
  --data '{"value":"on"}'

curl -X PATCH "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/settings/min_tls_version" \\
  -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json" \\
  --data '{"value":"1.2"}'"""

CF_DASH = """Cloudflare dashboard -> your domain
 1. DNS -> Records: the hostname must show the ORANGE cloud (Proxied). Grey-cloud
    (DNS only) records bypass Cloudflare, so no PQC is offered at the edge.
 2. SSL/TLS -> Edge Certificates -> TLS 1.3: set to On.
 3. SSL/TLS -> Edge Certificates -> Minimum TLS Version: TLS 1.2 (or 1.3).
 4. Cloudflare negotiates hybrid post-quantum key agreement (X25519MLKEM768) with
    PQ-capable browsers/clients on proxied hostnames once the above is in place."""

CLOUDFRONT_TF = """# Terraform - CloudFront distribution
resource "aws_cloudfront_distribution" "site" {
  # ...
  viewer_certificate {
    acm_certificate_arn      = aws_acm_certificate.site.arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"   # TLS 1.3-capable policy
  }
}"""

ELB_CLI = """# 1. list the post-quantum TLS policies available in your region
aws elbv2 describe-ssl-policies \\
  --query "SslPolicies[?contains(Name,'PQ')].Name" --output text

# 2. attach one that is TLS 1.3 capable to the HTTPS listener
aws elbv2 modify-listener \\
  --listener-arn <YOUR_LISTENER_ARN> \\
  --ssl-policy <POLICY_NAME_FROM_STEP_1>"""

GENERIC_EDGE = """# Fastest path if you can't upgrade the origin stack: terminate TLS at a PQC-capable edge.
# 1. Put the site behind Cloudflare (free plan is enough) or AWS CloudFront.
# 2. Point DNS at the edge and keep the origin certificate as-is.
# 3. Re-scan - the edge negotiates X25519MLKEM768 with modern clients."""

TLS13_NGINX = """ssl_protocols TLSv1.2 TLSv1.3;   # requires OpenSSL >= 1.1.1
# nginx -t && systemctl reload nginx"""

TLS13_APACHE = """SSLProtocol -all +TLSv1.2 +TLSv1.3   # requires OpenSSL >= 1.1.1
# apachectl configtest && systemctl reload apache2"""

CERT_ECDSA = """# Re-issue with an ECDSA P-256 key (smaller, faster, and no weaker vs. quantum than RSA-2048)
certbot certonly --key-type ecdsa --elliptic-curve secp256r1 -d {host}
# ...or generate a key + CSR manually:
openssl ecparam -genkey -name prime256v1 -noout -out {host}.key
openssl req -new -key {host}.key -out {host}.csr -subj "/CN={host}"
"""

CERT_RENEW = """certbot renew --force-renewal && systemctl reload nginx   # or apache2 / your service
# Automate: systemctl enable --now certbot.timer"""


def _pqc_item(platform: str, label: str, hosts: list[str]):
    h = hosts[0]
    verify = VERIFY.format(host=h)
    base = dict(
        id=f"pqc-kex-{platform}", severity="high", platform=platform, platform_label=label,
        title="Enable hybrid post-quantum key exchange" + ("" if platform == "generic" else f" on {label}"),
        summary="Negotiate X25519MLKEM768 so traffic recorded today can't be decrypted by a future quantum computer.",
        applies_to=hosts,
    )
    if platform == "cloudflare":
        base["steps"] = ["Confirm the hostname is proxied (orange cloud).", "Turn on TLS 1.3 and set the minimum TLS version.",
                         "Re-scan - proxied zones negotiate X25519MLKEM768 with PQ-capable clients."]
        base["snippets"] = [{"label": "Dashboard steps", "language": "text", "code": CF_DASH},
                            {"label": "Or via API", "language": "bash", "code": CF_TLS13}]
    elif platform == "nginx":
        base["steps"] = ["Check nginx is linked to OpenSSL 3.5+ (upgrade the package/container image if not).",
                         "Add the ssl_ecdh_curve line with the hybrid group first.", "Reload and verify."]
        base["snippets"] = [{"label": "nginx.conf", "language": "nginx", "code": NGINX_PQC},
                            {"label": "Verify", "language": "bash", "code": verify}]
    elif platform in ("apache", "litespeed"):
        base["steps"] = ["Check Apache is linked to OpenSSL 3.5+ (upgrade the OS package/container if not).",
                         "Add the Groups directive with the hybrid group first.", "Reload and verify."]
        base["snippets"] = [{"label": "Apache vhost", "language": "apache", "code": APACHE_PQC},
                            {"label": "Verify", "language": "bash", "code": verify}]
    elif platform == "cloudfront":
        base["steps"] = ["Use a TLS 1.3-capable viewer security policy (TLSv1.2_2021 or newer).",
                         "CloudFront offers hybrid PQ key exchange to supporting clients on those policies.",
                         "Re-scan after the distribution finishes deploying."]
        base["snippets"] = [{"label": "Terraform", "language": "hcl", "code": CLOUDFRONT_TF},
                            {"label": "Verify", "language": "bash", "code": verify}]
    elif platform == "aws_elb":
        base["steps"] = ["List the PQ-enabled TLS policies in your region.",
                         "Attach a TLS 1.3 + PQ policy to the HTTPS listener.", "Re-scan."]
        base["snippets"] = [{"label": "AWS CLI", "language": "bash", "code": ELB_CLI},
                            {"label": "Verify", "language": "bash", "code": verify}]
    else:
        base["steps"] = ["Your stack doesn't expose a documented PQC switch we can detect.",
                         "Upgrade the TLS terminator to OpenSSL 3.5+ / a PQ-capable build, or front it with a PQ-capable CDN.",
                         "Re-scan to confirm."]
        base["snippets"] = [{"label": "Front with a PQC-capable edge", "language": "text", "code": GENERIC_EDGE},
                            {"label": "Verify", "language": "bash", "code": verify}]
    return base


def _tls13_item(platform: str, label: str, hosts: list[str]):
    item = dict(
        id=f"tls13-{platform}", severity="critical", platform=platform, platform_label=label,
        title="Enable TLS 1.3" + ("" if platform == "generic" else f" on {label}"),
        summary="The server negotiated TLS 1.2 or older. PQC key exchange only exists in TLS 1.3.",
        applies_to=hosts,
    )
    if platform == "cloudflare":
        item["steps"] = ["SSL/TLS -> Edge Certificates -> TLS 1.3 -> On.", "Raise Minimum TLS Version to 1.2 or 1.3."]
        item["snippets"] = [{"label": "Dashboard steps", "language": "text", "code": CF_DASH}, {"label": "API", "language": "bash", "code": CF_TLS13}]
    elif platform == "nginx":
        item["steps"] = ["Make sure nginx is built with OpenSSL >= 1.1.1.", "Allow TLSv1.3 in ssl_protocols."]
        item["snippets"] = [{"label": "nginx.conf", "language": "nginx", "code": TLS13_NGINX}]
    elif platform in ("apache", "litespeed"):
        item["steps"] = ["Make sure Apache uses OpenSSL >= 1.1.1.", "Allow TLSv1.3 in SSLProtocol."]
        item["snippets"] = [{"label": "Apache vhost", "language": "apache", "code": TLS13_APACHE}]
    elif platform in ("cloudfront", "aws_elb"):
        item["steps"] = ["Move the listener/distribution to a TLS 1.3-capable security policy."]
        item["snippets"] = [{"label": "Terraform (CloudFront)" if platform == "cloudfront" else "AWS CLI (ALB/NLB)",
                             "language": "hcl" if platform == "cloudfront" else "bash",
                             "code": CLOUDFRONT_TF if platform == "cloudfront" else ELB_CLI}]
    else:
        item["steps"] = ["Upgrade the TLS terminator (OpenSSL >= 1.1.1 / current Schannel / current CDN config) and enable TLS 1.3."]
        item["snippets"] = [{"label": "Front with a modern edge", "language": "text", "code": GENERIC_EDGE}]
    return item


def build_remediations(endpoints: list[dict]) -> list[dict]:
    pqc: dict[str, dict] = {}
    tls: dict[str, dict] = {}
    cert_expired: list[str] = []
    cert_weak: list[str] = []
    cert_qv: list[str] = []
    for ep in endpoints:
        if not ep.get("reachable"):
            continue
        fids = {f["id"] for f in ep["findings"]}
        plat, label = ep["server"]["platform"], ep["server"]["label"]
        if plat in ("other", "unknown", "iis", "vercel", "azure", "akamai", "fastly"):
            plat, label = "generic", "your stack"
        if "KEX_CLASSICAL" in fids:
            pqc.setdefault(plat, {"label": label, "hosts": []})["hosts"].append(ep["hostname"])
        if "TLS_LEGACY" in fids:
            tls.setdefault(plat, {"label": label, "hosts": []})["hosts"].append(ep["hostname"])
        if fids & {"CERT_EXPIRED", "CERT_EXPIRING"}:
            cert_expired.append(ep["hostname"])
        if fids & {"CERT_RSA_WEAK", "CERT_DSA", "SIG_WEAK_HASH"}:
            cert_weak.append(ep["hostname"])
        if "CERT_QUANTUM_VULNERABLE" in fids:
            cert_qv.append(ep["hostname"])

    items: list[dict] = []
    for plat, v in tls.items():
        items.append(_tls13_item(plat, v["label"], v["hosts"]))
    if cert_expired:
        items.append(dict(
            id="cert-renew", severity="critical", platform="any", platform_label="Any",
            title="Renew expired / expiring certificates", summary="Certificates that are expired, or expire within 30 days, need renewing now.",
            applies_to=cert_expired, steps=["Renew the certificate.", "Automate renewal (ACME) so this can't recur."],
            snippets=[{"label": "certbot", "language": "bash", "code": CERT_RENEW}]))
    if cert_weak:
        items.append(dict(
            id="cert-reissue-strong", severity="critical", platform="any", platform_label="Any",
            title="Re-issue certificates with a modern key / hash",
            summary="Weak RSA keys, DSA or SHA-1 signatures are insecure today, quantum or not.",
            applies_to=cert_weak, steps=["Generate an ECDSA P-256 (or RSA-3072+) key.", "Re-issue and deploy the certificate."],
            snippets=[{"label": "ECDSA P-256", "language": "bash", "code": CERT_ECDSA.format(host=cert_weak[0])}]))
    for plat, v in pqc.items():
        items.append(_pqc_item(plat, v["label"], v["hosts"]))
    if cert_qv:
        items.append(dict(
            id="cert-pq-migration", severity="medium", platform="any", platform_label="Any",
            title="Plan certificate migration to post-quantum signatures",
            summary="All publicly trusted certificates today use RSA/ECDSA, which a quantum computer can forge. "
                    "ML-DSA / SLH-DSA certificates are not yet broadly available from public CAs, so prepare rather than act.",
            applies_to=cert_qv,
            steps=["Inventory every certificate (this report's CBOM is that inventory).",
                   "Shorten certificate lifetimes and automate issuance (ACME) for crypto-agility.",
                   "Track your CA's ML-DSA roadmap and re-scan quarterly."],
            snippets=[{"label": "Automate renewal", "language": "bash", "code": CERT_RENEW}]))
    items.sort(key=lambda i: SEVERITY_ORDER.get(i["severity"], 9))
    return items
