import copy
import re
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from . import config, db, payments
from .cbom import build_cbom
from .pipeline import run_scan
from .report_pdf import build_pdf
from .security import InvalidDomain, RateLimiter, normalize_domain

app = FastAPI(title="PQC Readiness Scanner API", docs_url=None if config.IS_PROD else "/docs", redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL, *config.CORS_EXTRA],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

executor = ThreadPoolExecutor(max_workers=config.MAX_CONCURRENT_SCANS)
_pending = 0
_pending_lock = threading.Lock()
limiter = RateLimiter(config.SCANS_PER_IP_PER_HOUR, 3600)

db.fail_stale_scans()


def client_ip(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return req.client.host if req.client else "unknown"


def _job(scan_id: str, domain: str):
    global _pending
    try:
        run_scan(scan_id, domain)
    finally:
        with _pending_lock:
            _pending -= 1


# ------------------------------------------------------------------ redaction
def _mask(host: str) -> str:
    first, _, rest = host.partition(".")
    return f"{first[:2]}{'•' * max(3, len(first) - 2)}.{rest}"


def redact(result: dict) -> dict:
    """Server-side paywall: locked rows never leave the server."""
    r = copy.deepcopy(result)
    visible = r["endpoints"][: config.FREE_ENDPOINTS]
    visible_names = {e["hostname"] for e in visible}
    locked = []
    for e in r["endpoints"][config.FREE_ENDPOINTS:]:
        locked.append({"locked": True, "masked_hostname": _mask(e["hostname"]),
                       "risk_level": e.get("risk_level"), "reachable": e.get("reachable")})
    for e in visible:  # certificate SAN lists / raw details are a paid feature
        if e.get("certificate"):
            e["certificate"]["sans"] = []
            e["certificate"]["issuer"] = None
    r["endpoints"] = visible + locked
    for item in r["remediations"]:
        hidden = [h for h in item["applies_to"] if h not in visible_names]
        item["applies_to"] = [h for h in item["applies_to"] if h in visible_names]
        item["applies_hidden"] = len(hidden)
        item["snippets"] = []
        item["snippets_locked"] = True
    r["locked_count"] = len(locked)
    return r


def _scan_or_404(scan_id: str) -> dict:
    scan = db.get_scan(scan_id)
    if not scan:
        raise HTTPException(404, "Scan not found")
    return scan


def _unlocked_result(scan_id: str) -> tuple[dict, dict]:
    scan = _scan_or_404(scan_id)
    if not scan["unlocked"]:
        raise HTTPException(402, "Payment required to download this report")
    if scan["status"] != "done" or not scan["result"]:
        raise HTTPException(409, "Scan not finished")
    return scan, scan["result"]


# --------------------------------------------------------------------- routes
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def get_config():
    return {
        "plans": {k: {kk: vv for kk, vv in v.items()} for k, v in config.PLANS.items()},
        "providers": payments.providers_available(),
        "free_endpoints": config.FREE_ENDPOINTS,
    }


class ScanIn(BaseModel):
    domain: str


@app.post("/api/scans")
def create_scan(body: ScanIn, request: Request):
    global _pending
    try:
        domain = normalize_domain(body.domain)
    except InvalidDomain as e:
        raise HTTPException(422, str(e))
    ip = client_ip(request)
    if not limiter.allow(ip):
        raise HTTPException(429, "Scan limit reached for now. Try again in an hour.")
    with _pending_lock:
        if _pending >= config.MAX_CONCURRENT_SCANS * 3:
            raise HTTPException(503, "Scanner is busy. Please retry in a minute.")
        _pending += 1
    scan_id = secrets.token_urlsafe(18)
    db.create_scan(scan_id, domain, ip)
    executor.submit(_job, scan_id, domain)
    return {"scan_id": scan_id, "domain": domain}


@app.get("/api/scans/{scan_id}")
def get_scan(scan_id: str):
    scan = _scan_or_404(scan_id)
    result = scan["result"]
    return JSONResponse(
        {
            "id": scan["id"],
            "domain": scan["domain"],
            "status": scan["status"],
            "stage": scan["stage"],
            "progress": {"done": scan["progress_done"], "total": scan["progress_total"]},
            "unlocked": bool(scan["unlocked"]),
            "plan": scan["plan"],
            "error": scan["error"],
            "result": (result if scan["unlocked"] else redact(result)) if result else None,
        },
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/scans/{scan_id}/cbom.json")
def download_cbom(scan_id: str):
    scan, result = _unlocked_result(scan_id)
    import json
    doc = build_cbom(result, scan_id)
    return Response(
        json.dumps(doc, indent=2), media_type="application/vnd.cyclonedx+json",
        headers={"Content-Disposition": f'attachment; filename="cbom-{scan["domain"]}.cdx.json"'},
    )


@app.get("/api/scans/{scan_id}/report.pdf")
def download_pdf(scan_id: str):
    scan, result = _unlocked_result(scan_id)
    return Response(
        build_pdf(result, scan_id), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="pqc-report-{scan["domain"]}.pdf"'},
    )


# ------------------------------------------------------------------- payments
class CheckoutIn(BaseModel):
    scan_id: str
    plan: str = "pass"
    provider: str
    currency: str = "inr"  # only used by razorpay ("inr" or "usd")


@app.post("/api/checkout")
def checkout(body: CheckoutIn):
    scan = _scan_or_404(body.scan_id)
    if scan["status"] != "done":
        raise HTTPException(409, "Scan not finished")
    if scan["unlocked"]:
        raise HTTPException(409, "Already unlocked")
    try:
        return payments.create_checkout(scan, body.plan, body.provider, body.currency)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:  # noqa: BLE001 - provider SDK errors
        raise HTTPException(502, "Payment provider error. Please try again.")


class RzpVerify(BaseModel):
    scan_id: str
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


@app.post("/api/razorpay/verify")
def razorpay_verify(body: RzpVerify):
    try:
        ok = payments.verify_razorpay_payment(
            body.scan_id, body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature)
    except Exception:  # noqa: BLE001 - bad signature or API error
        raise HTTPException(400, "Payment verification failed")
    if not ok:
        raise HTTPException(400, "Payment could not be matched to this scan")
    return {"unlocked": True}


@app.get("/api/stripe/confirm")
def stripe_confirm(scan_id: str, session_id: str):
    if not re.fullmatch(r"cs_[A-Za-z0-9_]+", session_id):
        raise HTTPException(400, "Bad session id")
    try:
        ok = payments.confirm_stripe_session(scan_id, session_id)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Could not verify payment")
    return {"unlocked": ok}


@app.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request):
    payload = await request.body()
    try:
        payments.handle_stripe_webhook(payload, request.headers.get("stripe-signature", ""))
    except Exception:  # noqa: BLE001 - bad signature => 400 so Stripe retries/logs
        raise HTTPException(400, "Invalid webhook")
    return {"received": True}


@app.post("/api/webhooks/razorpay")
async def razorpay_webhook(request: Request):
    body = await request.body()
    try:
        payments.handle_razorpay_webhook(body, request.headers.get("x-razorpay-signature", ""))
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Invalid webhook")
    return {"received": True}


if not config.IS_PROD:
    class MockPay(BaseModel):
        scan_id: str

    @app.post("/api/dev/mock-pay")
    def mock_pay(body: MockPay):
        _scan_or_404(body.scan_id)
        db.unlock_scan(body.scan_id, "pass")
        return {"unlocked": True}
