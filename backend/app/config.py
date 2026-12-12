import os

from dotenv import load_dotenv

load_dotenv()

ENV = os.getenv("ENV", "development")  # "production" disables mock checkout
IS_PROD = ENV == "production"

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pqc.db")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
# Comma-separated extra origins allowed by CORS (e.g. preview URLs)
CORS_EXTRA = [o.strip() for o in os.getenv("CORS_EXTRA", "").split(",") if o.strip()]

OPENSSL_BIN = os.getenv("OPENSSL_BIN", "")

# Scanner limits
MAX_HOSTS = int(os.getenv("MAX_HOSTS", "40"))
SCAN_WORKERS = int(os.getenv("SCAN_WORKERS", "10"))
MAX_CONCURRENT_SCANS = int(os.getenv("MAX_CONCURRENT_SCANS", "6"))
SCANS_PER_IP_PER_HOUR = int(os.getenv("SCANS_PER_IP_PER_HOUR", "8"))
FREE_ENDPOINTS = 4  # root + 3 subdomains

# Payments
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
# Set to "true" only after International Payments is activated in the Razorpay dashboard.
# It lets the $ option charge in USD through Razorpay (otherwise only INR is offered there).
RAZORPAY_INTERNATIONAL = os.getenv("RAZORPAY_INTERNATIONAL", "").strip().lower() in ("1", "true", "yes")

# Plans. Only "pass" is sellable today; the monitoring tiers need weekly
# re-scans + alerting which are not built yet.
PLANS = {
    "pass": {
        "name": "One-Time Compliance Pass",
        "inr": 4999,
        "usd": 79,
        "mode": "payment",
        "available": True,
    },
    "pro": {
        "name": "Pro Monitoring",
        "inr": 3999,
        "usd": 49,
        "mode": "subscription",
        "available": False,
    },
    "agency": {
        "name": "Agency / Auditor",
        "inr": 14999,
        "usd": 199,
        "mode": "subscription",
        "available": False,
    },
}
