"use client";
import { useEffect, useState } from "react";
import { api, AppConfig } from "@/lib/api";
import { Currency, fmt, providerFor, currencyAvailable } from "./PlanCards";

declare global { interface Window { Razorpay?: any } }

function loadRazorpay(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true);
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve(true);
    s.onerror = () => resolve(false);
    document.body.appendChild(s);
  });
}

export default function PricingModal({
  scanId, domain, cfg, cur, setCur, onClose, onPaid,
}: {
  scanId: string; domain: string; cfg: AppConfig; cur: Currency; setCur: (c: Currency) => void;
  onClose: () => void; onPaid: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const plan = cfg.plans.pass;
  const live = cfg.providers;
  const provider = providerFor(cur, live);
  const available = currencyAvailable(cur, live);

  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  async function pay(p: string) {
    setBusy(true);
    setErr("");
    try {
      const r = await api<any>("/api/checkout", { method: "POST", body: JSON.stringify({ scan_id: scanId, plan: "pass", provider: p, currency: cur }) });
      if (r.provider === "stripe") {
        window.location.href = r.url;
        return;
      }
      if (r.provider === "mock") {
        await api("/api/dev/mock-pay", { method: "POST", body: JSON.stringify({ scan_id: scanId }) });
        onPaid();
        return;
      }
      if (r.provider === "razorpay") {
        if (!(await loadRazorpay())) throw new Error("Could not load Razorpay. Check your connection / ad-blocker.");
        const rzp = new window.Razorpay({
          key: r.key_id, order_id: r.order_id, amount: r.amount, currency: r.currency,
          name: "PQC Readiness Scanner", description: r.description,
          theme: { color: "#7c6cff" },
          handler: async (resp: any) => {
            try {
              await api("/api/razorpay/verify", { method: "POST", body: JSON.stringify({ scan_id: scanId, ...resp }) });
            } catch { /* webhook will still unlock; polling picks it up */ }
            onPaid();
          },
          modal: { ondismiss: () => setBusy(false) },
        });
        rzp.open();
        return;
      }
    } catch (e: any) {
      setErr(e.message || "Payment could not be started");
    }
    setBusy(false);
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4" onClick={onClose} role="dialog" aria-modal="true">
      <div className="card w-full max-w-lg bg-panel p-6" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-bold">Unlock the full report</h2>
            <p className="mt-1 text-sm text-slate-400">for <b className="text-slate-200">{domain}</b></p>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white" aria-label="Close">✕</button>
        </div>

        <div className="mt-5 inline-flex rounded-lg border border-edge p-1 text-sm">
          {(["inr", "usd"] as Currency[]).map((c) => (
            <button key={c} onClick={() => setCur(c)}
              className={`rounded-md px-3 py-1 ${cur === c ? "bg-accent text-white" : "text-slate-300"}`}>
              {c === "inr" ? "India · ₹ (UPI / cards)" : "International · $ (cards)"}
            </button>
          ))}
        </div>

        <div className="mt-4 rounded-xl border border-accent/50 bg-accent/10 p-4">
          <div className="flex items-baseline justify-between">
            <span className="font-semibold">{plan.name}</span>
            <span className="text-2xl font-extrabold">{fmt(plan, cur)}</span>
          </div>
          <ul className="mt-3 space-y-1.5 text-sm text-slate-300">
            <li>✓ Every discovered subdomain, unblurred</li>
            <li>✓ Full certificate details per endpoint</li>
            <li>✓ CycloneDX 1.6 CBOM (JSON) + Executive PDF</li>
            <li>✓ Copy-paste fixes for Cloudflare, Nginx, Apache, AWS</li>
          </ul>
        </div>

        {err && <p className="mt-3 text-sm text-red-400" role="alert">{err}</p>}

        <button className="btn-primary mt-5 w-full" disabled={busy || !available} onClick={() => pay(provider)}>
          {busy ? "Opening checkout…" : available ? `Pay ${fmt(plan, cur)} securely` : "This payment option is not available yet"}
        </button>
        {live.mock && (
          <button className="btn-ghost mt-2 w-full text-xs" disabled={busy} onClick={() => pay("mock")}>
            Dev only: simulate successful payment
          </button>
        )}
        <p className="mt-3 text-center text-xs text-slate-500">
          One-time payment, no subscription. Report unlocks as soon as the payment is confirmed. By paying you agree to
          the <a href="/terms" target="_blank" rel="noopener" className="underline hover:text-slate-300">Terms</a>,{" "}
          <a href="/privacy" target="_blank" rel="noopener" className="underline hover:text-slate-300">Privacy Policy</a> and{" "}
          <a href="/refund" target="_blank" rel="noopener" className="underline hover:text-slate-300">Refund Policy</a>.
        </p>
      </div>
    </div>
  );
}
