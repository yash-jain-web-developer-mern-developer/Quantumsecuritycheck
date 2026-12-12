"""Stripe (global, USD) and Razorpay (INR, and USD when International Payments is enabled)
checkout + verification."""
import stripe

from . import config, db


def providers_available() -> dict:
    razorpay = bool(config.RAZORPAY_KEY_ID and config.RAZORPAY_KEY_SECRET)
    return {
        "stripe": bool(config.STRIPE_SECRET_KEY),
        "razorpay": razorpay,
        # USD through Razorpay only when the operator confirmed International Payments is on
        "razorpay_usd": razorpay and config.RAZORPAY_INTERNATIONAL,
        "mock": not config.IS_PROD,
    }


def _plan(plan_id: str) -> dict:
    p = config.PLANS.get(plan_id)
    if not p or not p["available"]:
        raise ValueError("That plan is not available yet.")
    return p


def _razorpay():
    import razorpay
    return razorpay.Client(auth=(config.RAZORPAY_KEY_ID, config.RAZORPAY_KEY_SECRET))


# ----------------------------------------------------------------- creation
def create_checkout(scan: dict, plan_id: str, provider: str, currency: str = "inr") -> dict:
    plan = _plan(plan_id)
    currency = (currency or "inr").lower()
    if currency not in ("inr", "usd"):
        raise ValueError("Unsupported currency.")
    scan_id, domain = scan["id"], scan["domain"]

    if provider == "stripe":
        if not config.STRIPE_SECRET_KEY:
            raise ValueError("Stripe is not configured.")
        stripe.api_key = config.STRIPE_SECRET_KEY
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "quantity": 1,
                "price_data": {
                    "currency": "usd", "unit_amount": plan["usd"] * 100,
                    "product_data": {"name": plan["name"], "description": f"CBOM + PDF report for {domain}"},
                },
            }],
            client_reference_id=scan_id,
            metadata={"scan_id": scan_id, "plan": plan_id},
            payment_intent_data={"metadata": {"scan_id": scan_id, "plan": plan_id}},
            success_url=f"{config.FRONTEND_URL}/scan/{scan_id}?paid=stripe&session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{config.FRONTEND_URL}/scan/{scan_id}?canceled=1",
        )
        return {"provider": "stripe", "url": session.url}

    if provider == "razorpay":
        if not (config.RAZORPAY_KEY_ID and config.RAZORPAY_KEY_SECRET):
            raise ValueError("Razorpay is not configured.")
        if currency == "usd" and not config.RAZORPAY_INTERNATIONAL:
            raise ValueError("Dollar payments are not enabled yet. Please pay in INR.")
        amount = plan[currency] * 100  # paise or cents
        try:
            order = _razorpay().order.create({
                "amount": amount, "currency": currency.upper(), "receipt": scan_id[:40], "payment_capture": 1,
                "notes": {"scan_id": scan_id, "plan": plan_id, "domain": domain, "currency": currency},
            })
        except Exception:
            if currency == "usd":  # most likely International Payments is not active on the account
                raise ValueError("Razorpay could not start a dollar payment. Please pay in INR or contact support.")
            raise
        return {
            "provider": "razorpay", "key_id": config.RAZORPAY_KEY_ID, "order_id": order["id"],
            "amount": amount, "currency": currency.upper(), "name": plan["name"],
            "description": f"CBOM + PDF report for {domain}",
        }

    if provider == "mock" and not config.IS_PROD:
        return {"provider": "mock"}
    raise ValueError("Unknown payment provider.")


# -------------------------------------------------------------- fulfilment
def _fulfil(provider, ref, scan_id, plan_id, email, amount, currency) -> bool:
    if not scan_id or not db.get_scan(scan_id) or plan_id not in config.PLANS:
        return False
    db.record_payment(provider, ref, scan_id, plan_id, email, amount, currency)
    db.unlock_scan(scan_id, plan_id)
    return True


def _as_dict(obj) -> dict:
    """Stripe SDK objects are not dicts (no .get); normalise to plain dicts."""
    for attr in ("to_dict_recursive", "to_dict"):
        if hasattr(obj, attr):
            return getattr(obj, attr)()
    return obj


def fulfil_stripe_session(session) -> bool:
    session = _as_dict(session)
    if session.get("payment_status") != "paid":
        return False
    md = session.get("metadata") or {}
    plan_id = md.get("plan")
    plan = config.PLANS.get(plan_id or "")
    # defend against metadata/price mismatch
    if not plan or session.get("amount_total") != plan["usd"] * 100 or session.get("currency") != "usd":
        return False
    return _fulfil("stripe", session["id"], md.get("scan_id"), plan_id,
                   (session.get("customer_details") or {}).get("email"), session.get("amount_total"), "usd")


def confirm_stripe_session(scan_id: str, session_id: str) -> bool:
    """Success-page fallback: ask Stripe directly (don't trust the browser)."""
    stripe.api_key = config.STRIPE_SECRET_KEY
    session = _as_dict(stripe.checkout.Session.retrieve(session_id))
    if (session.get("metadata") or {}).get("scan_id") != scan_id:
        return False
    return fulfil_stripe_session(session)


def handle_stripe_webhook(payload: bytes, sig_header: str) -> None:
    event = stripe.Webhook.construct_event(payload, sig_header, config.STRIPE_WEBHOOK_SECRET)
    if event["type"] in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        fulfil_stripe_session(event["data"]["object"])


def _fulfil_razorpay_order(order_id: str, payment_id: str, email: str | None) -> bool:
    order = _razorpay().order.fetch(order_id)
    notes = order.get("notes") or {}
    plan = config.PLANS.get(notes.get("plan", ""))
    currency = (notes.get("currency") or "inr").lower()  # orders made before USD support are INR
    if currency not in ("inr", "usd") or not plan:
        return False
    # the order itself (not just our notes) must be in the currency we expect, for the full price
    if (order.get("currency") or "INR").lower() != currency:
        return False
    if order.get("status") != "paid" or order.get("amount_paid") != plan[currency] * 100:
        return False
    return _fulfil("razorpay", payment_id, notes.get("scan_id"), notes.get("plan"), email,
                   order.get("amount_paid"), currency)


def verify_razorpay_payment(scan_id: str, order_id: str, payment_id: str, signature: str) -> bool:
    client = _razorpay()
    client.utility.verify_payment_signature({
        "razorpay_order_id": order_id, "razorpay_payment_id": payment_id, "razorpay_signature": signature,
    })  # raises SignatureVerificationError on mismatch
    order = client.order.fetch(order_id)
    if (order.get("notes") or {}).get("scan_id") != scan_id:
        return False
    return _fulfil_razorpay_order(order_id, payment_id, None)


def handle_razorpay_webhook(body: bytes, signature: str) -> None:
    _razorpay().utility.verify_webhook_signature(body.decode(), signature, config.RAZORPAY_WEBHOOK_SECRET)
    import json
    event = json.loads(body)
    if event.get("event") in ("payment.captured", "order.paid"):
        pay = (event.get("payload", {}).get("payment") or {}).get("entity") or {}
        if pay.get("order_id") and pay.get("id"):
            _fulfil_razorpay_order(pay["order_id"], pay["id"], pay.get("email"))
