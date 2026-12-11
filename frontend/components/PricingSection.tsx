"use client";
import { useEffect, useState } from "react";
import { api, AppConfig } from "@/lib/api";
import PlanCards, { Currency } from "./PlanCards";

export default function PricingSection() {
  const [cfg, setCfg] = useState<AppConfig | null>(null);
  const [cur, setCur] = useState<Currency>("usd");
  useEffect(() => {
    api<AppConfig>("/api/config").then(setCfg).catch(() => {});
    try { if (Intl.DateTimeFormat().resolvedOptions().timeZone?.match(/Asia\/(Kolkata|Calcutta)/)) setCur("inr"); } catch {}
  }, []);
  return (
    <section id="pricing" className="mx-auto max-w-6xl px-5 py-16">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold">Simple, self-serve pricing</h2>
          <p className="mt-1 text-slate-400">Scan free. Pay once to unlock the compliance-ready CBOM.</p>
        </div>
        <div className="inline-flex rounded-lg border border-edge p-1 text-sm">
          {(["inr", "usd"] as Currency[]).map((c) => (
            <button key={c} onClick={() => setCur(c)} className={`rounded-md px-3 py-1 ${cur === c ? "bg-accent text-white" : "text-slate-300"}`}>
              {c === "inr" ? "₹ INR" : "$ USD"}
            </button>
          ))}
        </div>
      </div>
      <PlanCards cfg={cfg} cur={cur} />
      <p className="mt-4 text-xs text-slate-500">
        Payment is taken after your scan, on the results page. Pro Monitoring and Agency plans (scheduled re-scans, alerts, white-label PDFs) are coming soon.
      </p>
    </section>
  );
}
