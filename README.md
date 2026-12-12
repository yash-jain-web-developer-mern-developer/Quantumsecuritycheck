# PQReady - Post-Quantum Readiness Scanner

Self-serve SaaS: scan a domain (+ subdomains from Certificate Transparency) for quantum-vulnerable TLS,
score it A-F, and sell a CycloneDX 1.6 CBOM + executive PDF.

```
backend/   FastAPI + OpenSSL 3.5 scanner, scoring, remediation, CBOM, PDF, Stripe/Razorpay   -> Render (Docker)
frontend/  Next.js 14 + Tailwind                                                             -> Vercel
```

## Run locally
```powershell
# backend (needs OpenSSL >= 3.5 on PATH: `openssl version`)
cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
# frontend
cd frontend; npm install; $env:NEXT_PUBLIC_API_URL="http://localhost:8000"; npm run dev
# tests
cd backend; .\.venv\Scripts\pip install -r requirements-dev.txt; .\.venv\Scripts\python -m pytest -q tests
```
With `ENV` unset the payment modal shows a "simulate payment" button; it does not exist when `ENV=production`.

## Go live checklist
1. **Push to GitHub** (this folder is not a git repo yet: `git init`, commit, push).
2. **Supabase**: new project -> Settings -> Database -> copy the connection string -> `DATABASE_URL`. Tables are created on first boot.
3. **Render**: New -> Blueprint -> pick the repo (uses `render.yaml`). `render.yaml` is on the **free** plan for testing (it sleeps when idle and can drop a running scan); change it to `plan: starter` before launching to real users. Fill the env vars (see `backend/.env.example`).
   The Docker build fails on purpose if the image's OpenSSL is older than 3.5.
   Keep **1 instance** (scan queue and rate limiter are in-process memory).
4. **Vercel**: import repo, Root Directory = `frontend`, env `NEXT_PUBLIC_API_URL=<your Render URL>`.
   Then set Render's `FRONTEND_URL` to the Vercel URL (CORS + Stripe redirects) and redeploy the API.
5. **Stripe** (global, USD): API key -> `STRIPE_SECRET_KEY`. Webhook endpoint `https://<render-url>/api/webhooks/stripe`,
   events `checkout.session.completed` + `checkout.session.async_payment_succeeded` -> signing secret -> `STRIPE_WEBHOOK_SECRET`.
6. **Razorpay** (India, INR): live keys -> `RAZORPAY_KEY_ID/SECRET`. Webhook `https://<render-url>/api/webhooks/razorpay`,
   events `payment.captured` + `order.paid`, set a secret -> `RAZORPAY_WEBHOOK_SECRET`. Order auto-capture must be on.
   **Dollar payments without Stripe:** activate *International Payments* in the Razorpay dashboard, then set
   `RAZORPAY_INTERNATIONAL=true` on Render. The $ option then charges USD through Razorpay. Leave it unset until
   Razorpay confirms activation, otherwise dollar checkouts will fail (the app shows a clear message and the buyer can pay in INR).
7. **Smoke test with real money**: scan a domain you own, pay the lowest-friction way, confirm unlock + both downloads. Refund yourself.

Both providers require Terms, Privacy and Refund pages on the site before live activation: they are at `/terms`, `/privacy`
and `/refund`. Set the `NEXT_PUBLIC_COMPANY_*` / `NEXT_PUBLIC_CONTACT_EMAIL` env vars on Vercel first (see `frontend/.env.example`).

## Behaviour worth knowing
- The paywall is enforced **server-side**: locked subdomains are masked in the API response, downloads return 402 until paid.
- Unlock is fulfilled by signed webhook (primary) and by a server-to-server verification on the return page (fast path).
  Amount, currency and plan are re-checked against server-side prices; payments are idempotent.
- Scanner only connects to public IPs it resolved and pinned itself (SSRF guard); max 40 hosts/scan; 8 scans/IP/hour.
- crt.sh is flaky, so crt.sh and certspotter are queried in parallel and merged.
- Scores: start 100; TLS 1.2 -30, classical key exchange -35, RSA cert -20 / ECDSA -15, expired -20, weak RSA/DSA -35.
  Root domain counts double. A needs a post-quantum certificate (A >= 90), which almost no public site has yet.

## Not built yet
Pro Monitoring and Agency tiers (weekly re-scans, email/Slack alerts, white-label PDF logo) are shown as "Coming soon"
and cannot be purchased. Only Free and the One-Time Compliance Pass are live.
