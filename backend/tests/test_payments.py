import hashlib, hmac, json, os, time

import pytest
from fastapi.testclient import TestClient
from app import config, db, payments
from app.main import app

client = TestClient(app)
SECRET = "whsec_test"


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(config, "STRIPE_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr(config, "RAZORPAY_WEBHOOK_SECRET", "rzp_whsec")
    monkeypatch.setattr(config, "RAZORPAY_KEY_ID", "k")
    monkeypatch.setattr(config, "RAZORPAY_KEY_SECRET", "s")
    with db.conn() as c:
        c.execute(db.scans.delete().where(db.scans.c.id == "scanA"))
        c.execute(db.payments.delete())
    db.create_scan("scanA", "example.com", "1.1.1.1")
    db.update_scan("scanA", status="done", unlocked=False, plan=None, result={"domain": "example.com"})
    yield
    db.update_scan("scanA", unlocked=False)


def stripe_event(scan_id="scanA", amount=7900, currency="usd", status="paid", plan="pass"):
    return json.dumps({
        "id": "evt_1", "object": "event", "type": "checkout.session.completed", "api_version": "2024-06-20",
        "data": {"object": {"id": "cs_test_1", "object": "checkout.session", "payment_status": status,
                            "amount_total": amount, "currency": currency,
                            "metadata": {"scan_id": scan_id, "plan": plan},
                            "customer_details": {"email": "buyer@example.com"}}},
    }).encode()


def sign(payload: bytes, secret=SECRET):
    t = int(time.time())
    sig = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={t},v1={sig}"


def unlocked():
    return db.get_scan("scanA")["unlocked"]


def test_stripe_webhook_unlocks_and_is_idempotent():
    p = stripe_event()
    assert client.post("/api/webhooks/stripe", content=p, headers={"stripe-signature": sign(p)}).status_code == 200
    assert unlocked()
    assert client.post("/api/webhooks/stripe", content=p, headers={"stripe-signature": sign(p)}).status_code == 200


def test_stripe_forged_signature_rejected():
    p = stripe_event()
    r = client.post("/api/webhooks/stripe", content=p, headers={"stripe-signature": sign(p, "wrong")})
    assert r.status_code == 400 and not unlocked()


def test_stripe_tampered_body_rejected():
    p = stripe_event()
    sig = sign(p)
    r = client.post("/api/webhooks/stripe", content=stripe_event(scan_id="scanB"), headers={"stripe-signature": sig})
    assert r.status_code == 400 and not unlocked()


@pytest.mark.parametrize("kw", [dict(amount=100), dict(currency="inr"), dict(status="unpaid"), dict(plan="agency")])
def test_stripe_wrong_amount_status_or_plan_does_not_unlock(kw):
    p = stripe_event(**kw)
    client.post("/api/webhooks/stripe", content=p, headers={"stripe-signature": sign(p)})
    assert not unlocked()


def test_razorpay_webhook_unlocks(monkeypatch):
    class FakeOrder:
        def fetch(self, oid):
            return {"id": oid, "status": "paid", "amount_paid": 499900, "notes": {"scan_id": "scanA", "plan": "pass"}}
    class FakeClient:
        order = FakeOrder()
        class utility:
            @staticmethod
            def verify_webhook_signature(body, sig, secret):
                exp = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
                if not hmac.compare_digest(exp, sig):
                    raise ValueError("bad sig")
    monkeypatch.setattr(payments, "_razorpay", lambda: FakeClient())
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_1", "email": "x@y.z"}}}}).encode()
    good = hmac.new(b"rzp_whsec", body, hashlib.sha256).hexdigest()
    assert client.post("/api/webhooks/razorpay", content=body, headers={"x-razorpay-signature": "nope"}).status_code == 400
    assert not unlocked()
    assert client.post("/api/webhooks/razorpay", content=body, headers={"x-razorpay-signature": good}).status_code == 200
    assert unlocked()


def test_razorpay_underpaid_order_does_not_unlock(monkeypatch):
    class FakeClient:
        class order:
            @staticmethod
            def fetch(oid):
                return {"status": "paid", "amount_paid": 100, "notes": {"scan_id": "scanA", "plan": "pass"}}
    monkeypatch.setattr(payments, "_razorpay", lambda: FakeClient())
    assert payments._fulfil_razorpay_order("order_1", "pay_2", None) is False
    assert not unlocked()


class _FakeRzp:
    """Records order.create payloads and serves a canned order on fetch."""
    def __init__(self, fetched=None, fail_create=False):
        self.created, self._fetched, self._fail = [], fetched, fail_create
        outer = self

        class order:
            @staticmethod
            def create(data):
                if outer._fail:
                    raise RuntimeError("razorpay rejected")
                outer.created.append(data)
                return {"id": "order_new"}

            @staticmethod
            def fetch(oid):
                return outer._fetched
        self.order = order


def _paid_order(amount, currency, notes_currency, status="paid"):
    notes = {"scan_id": "scanA", "plan": "pass"}
    if notes_currency:
        notes["currency"] = notes_currency
    return {"id": "order_1", "status": status, "amount_paid": amount, "currency": currency, "notes": notes}


def test_razorpay_usd_checkout_disabled_until_international_enabled(monkeypatch):
    monkeypatch.setattr(config, "RAZORPAY_INTERNATIONAL", False)
    monkeypatch.setattr(payments, "_razorpay", lambda: _FakeRzp())
    r = client.post("/api/checkout", json={"scan_id": "scanA", "provider": "razorpay", "currency": "usd"})
    assert r.status_code == 400 and "not enabled" in r.json()["detail"]


def test_razorpay_usd_checkout_creates_dollar_order(monkeypatch):
    monkeypatch.setattr(config, "RAZORPAY_INTERNATIONAL", True)
    fake = _FakeRzp()
    monkeypatch.setattr(payments, "_razorpay", lambda: fake)
    r = client.post("/api/checkout", json={"scan_id": "scanA", "provider": "razorpay", "currency": "usd"})
    assert r.status_code == 200
    body = r.json()
    assert body["amount"] == 7900 and body["currency"] == "USD" and body["order_id"] == "order_new"
    assert fake.created[0]["currency"] == "USD" and fake.created[0]["amount"] == 7900
    assert fake.created[0]["notes"]["currency"] == "usd"


def test_razorpay_checkout_defaults_to_inr(monkeypatch):
    fake = _FakeRzp()
    monkeypatch.setattr(payments, "_razorpay", lambda: fake)
    r = client.post("/api/checkout", json={"scan_id": "scanA", "provider": "razorpay"})
    assert r.status_code == 200 and r.json()["amount"] == 499900 and r.json()["currency"] == "INR"


def test_razorpay_usd_order_failure_gives_clear_message(monkeypatch):
    monkeypatch.setattr(config, "RAZORPAY_INTERNATIONAL", True)
    monkeypatch.setattr(payments, "_razorpay", lambda: _FakeRzp(fail_create=True))
    r = client.post("/api/checkout", json={"scan_id": "scanA", "provider": "razorpay", "currency": "usd"})
    assert r.status_code == 400 and "dollar" in r.json()["detail"].lower()


def test_checkout_rejects_unknown_currency():
    r = client.post("/api/checkout", json={"scan_id": "scanA", "provider": "razorpay", "currency": "eur"})
    assert r.status_code == 400


def test_razorpay_usd_paid_order_unlocks(monkeypatch):
    monkeypatch.setattr(payments, "_razorpay", lambda: _FakeRzp(_paid_order(7900, "USD", "usd")))
    assert payments._fulfil_razorpay_order("order_1", "pay_usd", "b@x.y") is True
    assert unlocked()


@pytest.mark.parametrize("order", [
    _paid_order(7900, "INR", "usd"),      # order currency doesn't match what we recorded
    _paid_order(7900, "INR", "inr"),      # dollar-sized amount in rupees (underpaid)
    _paid_order(499900, "USD", "usd"),    # wrong amount for dollars
    _paid_order(7900, "USD", "usd", status="created"),
    _paid_order(7900, "USD", "eur"),      # unknown currency in notes
])
def test_razorpay_mismatched_currency_or_amount_does_not_unlock(monkeypatch, order):
    monkeypatch.setattr(payments, "_razorpay", lambda: _FakeRzp(order))
    assert payments._fulfil_razorpay_order("order_1", "pay_x", None) is False
    assert not unlocked()


def test_razorpay_legacy_order_without_currency_still_unlocks_as_inr(monkeypatch):
    legacy = {"status": "paid", "amount_paid": 499900, "notes": {"scan_id": "scanA", "plan": "pass"}}
    monkeypatch.setattr(payments, "_razorpay", lambda: _FakeRzp(legacy))
    assert payments._fulfil_razorpay_order("order_1", "pay_old", None) is True


def test_providers_report_razorpay_usd_only_when_flag_set(monkeypatch):
    monkeypatch.setattr(config, "RAZORPAY_INTERNATIONAL", False)
    assert payments.providers_available()["razorpay_usd"] is False
    monkeypatch.setattr(config, "RAZORPAY_INTERNATIONAL", True)
    assert payments.providers_available()["razorpay_usd"] is True


def test_cannot_download_before_paying():
    assert client.get("/api/scans/scanA/cbom.json").status_code == 402
    assert client.get("/api/scans/scanA/report.pdf").status_code == 402
