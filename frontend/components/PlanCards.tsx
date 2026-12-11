"use client";
import type { AppConfig } from "@/lib/api";

export type Currency = "inr" | "usd";
export const fmt = (plan: { inr: number; usd: number }, cur: Currency) =>
  cur === "inr" ? `₹${plan.inr.toLocaleString("en-IN")}` : `$${plan.usd}`;

/** Currency to show first. If only one payment provider is configured, use the
 *  currency it can charge; otherwise guess from the visitor's timezone. */
export function defaultCurrency(providers?: AppConfig["providers"]): Currency {
  if (providers && providers.razorpay && !providers.stripe) return "inr";
  if (providers && providers.stripe && !providers.razorpay) return "usd";
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    if (/^Asia\/(Kolkata|Calcutta)$/.test(tz)) return "inr";
  } catch {}
  return "usd";
}

const FEATURES: Record<string, string[]> = {
  free: ["Root domain + 3 subdomains", "Basic A–F quantum readiness score", "Risk summary for every endpoint"],
  pass: [
    "Unlimited subdomains for 1 domain",
    "Full CycloneDX 1.6 CBOM (JSON)",
    "Executive PDF report",
    "Copy-paste fixes: Cloudflare, Nginx, Apache, AWS",
  ],
  pro: ["Up to 5 domains", "Automated weekly re-scans", "Email / Slack alerts on weak certificates"],
  agency: ["Unlimited scans", "Custom logo on white-label PDFs", "Everything in Pro"],
};

export default function PlanCards({
  cfg, cur, onBuy, compact,
}: { cfg: AppConfig | null; cur: Currency; onBuy?: () => void; compact?: boolean }) {
  const plans = cfg?.plans;
  const cards: { key: string; name: string; price: string; per?: string; available: boolean; cta?: string }[] = [
    { key: "free", name: "Free Scan", price: cur === "inr" ? "₹0" : "$0", available: true },
    ...(plans
      ? (["pass", "pro", "agency"] as const).map((k) => ({
          key: k, name: plans[k].name, price: fmt(plans[k], cur),
          per: plans[k].mode === "subscription" ? "/mo" : " one-time", available: plans[k].available,
        }))
      : []),
  ];
  return (
    <div className={`grid gap-4 ${compact ? "md:grid-cols-2" : "sm:grid-cols-2 lg:grid-cols-4"}`}>
      {cards.map((c) => {
        const hot = c.key === "pass";
        return (
          <div key={c.key} className={`card flex flex-col p-5 ${hot ? "border-accent ring-1 ring-accent/60" : ""} ${!c.available ? "opacity-60" : ""}`}>
            {hot && <span className="mb-2 w-fit rounded-full bg-accent/20 px-2 py-0.5 text-xs font-semibold text-accent">Most popular</span>}
            <h3 className="font-semibold">{c.name}</h3>
            <div className="mt-2 text-3xl font-extrabold">{c.price}<span className="text-sm font-normal text-slate-400">{c.per}</span></div>
            <ul className="mt-4 flex-1 space-y-2 text-sm text-slate-300">
              {FEATURES[c.key].map((f) => <li key={f} className="flex gap-2"><span className="text-emerald-400">✓</span>{f}</li>)}
            </ul>
            {!c.available && <div className="mt-4 rounded-lg border border-edge px-3 py-2 text-center text-xs text-slate-400">Coming soon</div>}
            {hot && onBuy && <button onClick={onBuy} className="btn-primary mt-4 w-full">Unlock full report</button>}
          </div>
        );
      })}
    </div>
  );
}
