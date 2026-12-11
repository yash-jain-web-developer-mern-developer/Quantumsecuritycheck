"""Orchestrates one scan job: discover -> resolve -> TLS scan -> score -> remediate."""
from datetime import datetime, timezone

from . import config, db
from .remediation import build_remediations
from .scanner import discover_hosts, filter_resolvable, scan_hosts
from .scoring import evaluate_endpoint, summarize


def run_scan(scan_id: str, domain: str) -> None:
    try:
        db.update_scan(scan_id, status="running", stage="Discovering subdomains via Certificate Transparency logs")
        candidates, meta = discover_hosts(domain)

        db.update_scan(scan_id, stage="Resolving DNS for discovered hostnames")
        alive = filter_resolvable(candidates)
        if domain not in alive:
            alive.insert(0, domain)  # always test the root, even if DNS is odd
        total_alive = len(alive)
        to_scan = alive[: config.MAX_HOSTS]

        db.update_scan(
            scan_id, stage="Inspecting TLS & post-quantum support", progress_done=0, progress_total=len(to_scan)
        )

        def progress(done, total):
            db.update_scan(scan_id, progress_done=done, progress_total=total)

        endpoints = scan_hosts(to_scan, progress)
        for ep in endpoints:
            evaluate_endpoint(ep)

        root, subs = endpoints[0], endpoints[1:]
        subs.sort(key=lambda e: (not e["reachable"], e["hostname"].count("."), e["hostname"]))
        endpoints = [root] + subs

        summary = summarize(endpoints)
        if summary["score"] is None:
            db.update_scan(
                scan_id,
                status="failed",
                error=f"No TLS service answered on port 443 for {domain} or any discovered subdomain.",
            )
            return

        result = {
            "domain": domain,
            "scanned_at": datetime.now(timezone.utc).isoformat(),
            "discovery": {
                "source": meta["source"],
                "ct_names_found": meta["ct_names_found"],
                "resolvable": total_alive,
                "scanned": len(to_scan),
                "truncated": total_alive > len(to_scan),
                "warnings": meta["warnings"],
            },
            "summary": summary,
            "endpoints": endpoints,
            "remediations": build_remediations(endpoints),
        }
        db.update_scan(scan_id, status="done", stage="Complete", result=result)
    except Exception as e:  # noqa: BLE001
        db.update_scan(scan_id, status="failed", error=f"Scan failed unexpectedly ({type(e).__name__}).")
