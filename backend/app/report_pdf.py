"""Executive PDF report (ReportLab)."""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle,
)

NAVY = colors.HexColor("#0b1b3a")
ACCENT = colors.HexColor("#6d5dfc")
MUTED = colors.HexColor("#5b6477")
RISK_COLOR = {
    "critical": colors.HexColor("#c62828"), "high": colors.HexColor("#e65100"),
    "medium": colors.HexColor("#b38600"), "low": colors.HexColor("#2e7d32"),
    "unreachable": colors.HexColor("#757575"),
}
GRADE_COLOR = {"A": "#2e7d32", "B": "#558b2f", "C": "#b38600", "D": "#e65100", "F": "#c62828"}


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], textColor=NAVY, fontSize=24, alignment=0, spaceAfter=2),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], textColor=NAVY, fontSize=14, spaceBefore=14, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=ss["Heading3"], textColor=NAVY, fontSize=11, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=13.5),
        "small": ParagraphStyle("s", parent=ss["BodyText"], fontSize=8, leading=10.5, textColor=MUTED),
        "cell": ParagraphStyle("c", parent=ss["BodyText"], fontSize=8, leading=10),
        "cellb": ParagraphStyle("cb", parent=ss["BodyText"], fontSize=8, leading=10, textColor=colors.white),
        "grade": ParagraphStyle("g", parent=ss["Title"], fontSize=64, alignment=TA_CENTER, leading=66, spaceAfter=0),
        "mono": ParagraphStyle("m", fontName="Courier", fontSize=7, leading=8.6),
    }


def _esc(s) -> str:
    return str(s if s is not None else "-").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_pdf(result: dict, scan_id: str, brand: str = "PQC Readiness Scanner") -> bytes:
    st = _styles()
    s = result["summary"]
    domain = result["domain"]
    buf = io.BytesIO()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, A4[1] - 10 * mm, A4[0], 10 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(15 * mm, A4[1] - 6.5 * mm, brand)
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 6.5 * mm, "Post-Quantum Cryptography Readiness Report")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(15 * mm, 8 * mm, f"{domain}  |  Scan {scan_id[:8]}  |  Confidential")
        canvas.drawRightString(A4[0] - 15 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=18 * mm, bottomMargin=16 * mm,
                            title=f"PQC Readiness Report - {domain}", author=brand)
    story: list = []
    scanned = datetime.fromisoformat(result["scanned_at"]).strftime("%d %b %Y, %H:%M UTC")

    story += [Paragraph("Quantum Readiness Report", st["title"]),
              Paragraph(f"<b>{_esc(domain)}</b> &nbsp;|&nbsp; Scanned {scanned}", st["body"]), Spacer(1, 8)]

    gcol = GRADE_COLOR[s["grade"]]
    grade_cell = [Paragraph(f'<font color="{gcol}">{s["grade"]}</font>', st["grade"]),
                  Paragraph(f'<para alignment="center"><b>{s["score"]}</b> / 100</para>', st["body"])]
    rc = s["risk_counts"]
    stats = [
        ["Endpoints scanned", s["total"], "Hybrid PQC key exchange", f'{s["pqc_key_exchange"]} / {s["reachable"]}'],
        ["TLS 1.3 enabled", f'{s["tls13"]} / {s["reachable"]}', "Post-quantum certificates", f'{s["pq_certificates"]} / {s["reachable"]}'],
        ["Critical risk", rc["critical"], "High risk", rc["high"]],
        ["Medium risk", rc["medium"], "Low risk", rc["low"]],
    ]
    stat_tbl = Table([[Paragraph(_esc(a), st["cell"]), Paragraph(f"<b>{_esc(b)}</b>", st["cell"]),
                       Paragraph(_esc(c), st["cell"]), Paragraph(f"<b>{_esc(d)}</b>", st["cell"])] for a, b, c, d in stats],
                     colWidths=[38 * mm, 18 * mm, 42 * mm, 18 * mm])
    stat_tbl.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#dde1ea")),
                                  ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    top = Table([[grade_cell, stat_tbl]], colWidths=[45 * mm, 125 * mm])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOX", (0, 0), (0, 0), 0.8, NAVY),
                             ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#f4f6fb")),
                             ("LEFTPADDING", (1, 0), (1, 0), 12)]))
    story += [top, Spacer(1, 6)]

    # Executive summary
    if s["pqc_key_exchange"] == s["reachable"]:
        verdict = "All scanned endpoints negotiate a hybrid post-quantum key exchange, protecting recorded traffic against future decryption."
    elif s["pqc_key_exchange"] == 0:
        verdict = ("No scanned endpoint negotiates a post-quantum key exchange. Encrypted traffic captured today remains "
                   "exposed to 'harvest now, decrypt later' attacks.")
    else:
        verdict = f'{s["pqc_key_exchange"]} of {s["reachable"]} scanned endpoints negotiate hybrid post-quantum key exchange; the rest remain exposed.'
    story += [Paragraph("Executive summary", st["h2"]), Paragraph(_esc(verdict), st["body"]),
              Paragraph("Key exchange (confidentiality) is the urgent item: it can be upgraded to ML-KEM hybrids today. "
                        "Certificate signatures (authenticity) are still RSA/ECDSA across the public web because publicly trusted "
                        "ML-DSA/SLH-DSA certificates are not yet broadly issued; treat those as a migration-planning item.", st["body"])]

    # Endpoint table
    story.append(Paragraph("Endpoint inventory", st["h2"]))
    hdr = ["Hostname", "TLS", "Key exchange", "Certificate key", "Expires", "Platform", "Risk"]
    rows = [[Paragraph(f"<b>{h}</b>", st["cellb"]) for h in hdr]]
    for ep in result["endpoints"]:
        if not ep.get("reachable"):
            rows.append([Paragraph(_esc(ep["hostname"]), st["cell"])] + [Paragraph("-", st["cell"])] * 5 +
                        [Paragraph("<b>No TLS</b>", st["cell"])])
            continue
        c = ep["certificate"] or {}
        rc_ = RISK_COLOR[ep["risk_level"]]
        kx = ep["key_exchange"]
        rows.append([
            Paragraph(_esc(ep["hostname"]), st["cell"]), Paragraph(_esc(ep["tls_version"]), st["cell"]),
            Paragraph(_esc(kx["group"]) + (" (PQC)" if kx["pqc"] else ""), st["cell"]),
            Paragraph(_esc(c.get("key_algorithm")), st["cell"]),
            Paragraph(_esc((c.get("not_after") or "")[:10]), st["cell"]),
            Paragraph(_esc(ep["server"]["label"]), st["cell"]),
            Paragraph(f'<font color="{rc_.hexval()}"><b>{ep["risk_level"].upper()}</b></font>', st["cell"]),
        ])
    tbl = Table(rows, colWidths=[41 * mm, 9 * mm, 32 * mm, 26 * mm, 21 * mm, 24 * mm, 17 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f7fb")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#dde1ea")),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tbl)
    d = result["discovery"]
    story.append(Paragraph(
        f'Discovery source: {_esc(d["source"])} (Certificate Transparency). {d["resolvable"]} resolvable hostnames found; '
        f'{d["scanned"]} scanned' + (" (capped - re-scan to cover the remainder)." if d["truncated"] else "."), st["small"]))

    # Findings / remediation
    story.append(PageBreak())
    story.append(Paragraph("Prioritised remediation", st["h2"]))
    if not result["remediations"]:
        story.append(Paragraph("No remediation required.", st["body"]))
    for i, r in enumerate(result["remediations"], 1):
        col = RISK_COLOR.get(r["severity"], MUTED)
        block = [
            Paragraph(f'<font color="{col.hexval()}"><b>{r["severity"].upper()}</b></font> &nbsp; {i}. {_esc(r["title"])}', st["h3"]),
            Paragraph(_esc(r["summary"]), st["body"]),
            Paragraph("<b>Applies to:</b> " + _esc(", ".join(r["applies_to"][:12])) +
                      (f" (+{len(r['applies_to']) - 12} more)" if len(r["applies_to"]) > 12 else ""), st["small"]),
        ]
        for n, step in enumerate(r.get("steps", []), 1):
            block.append(Paragraph(f"{n}. {_esc(step)}", st["body"]))
        sn = (r.get("snippets") or [None])[0]
        if sn:
            code = "\n".join(sn["code"].splitlines()[:18])
            pre = Preformatted(code, st["mono"])
            box = Table([[pre]], colWidths=[170 * mm])
            box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f3f9")),
                                     ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5d9e6")),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5)]))
            block += [Spacer(1, 3), Paragraph(f"<i>{_esc(sn['label'])}</i>", st["small"]), box]
        story += [KeepTogether(block), HRFlowable(width="100%", thickness=0.3, color=colors.HexColor("#dde1ea"))]

    story += [Paragraph("Methodology & scope", st["h2"]),
              Paragraph("Hostnames were discovered from public Certificate Transparency logs and resolved via DNS. Each endpoint on "
                        "port 443 was probed with an OpenSSL 3.5 TLS handshake that offers hybrid post-quantum groups "
                        "(X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024) ahead of classical groups. Scoring deducts for "
                        "TLS 1.2 or older, classical-only key exchange, RSA/ECDSA certificate keys, weak or expired certificates. "
                        "This is an external, point-in-time assessment of publicly reachable TLS endpoints only; it does not cover "
                        "internal systems, VPN/SSH/email protocols or application-level cryptography. A machine-readable CycloneDX 1.6 "
                        "CBOM accompanies this report.", st["body"])]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
