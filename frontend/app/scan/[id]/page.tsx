"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { API, api, AppConfig, Scan } from "@/lib/api";
import ScoreGauge from "@/components/ScoreGauge";
import EndpointTable from "@/components/EndpointTable";
import RemediationDrawer from "@/components/RemediationDrawer";
import PricingModal from "@/components/PricingModal";
import { defaultCurrency, type Currency } from "@/components/PlanCards";
import { LEGAL } from "@/lib/legal";

const VERDICT: Record<string, string> = {
  A: "Excellent - quantum-ready.",
  B: "Good - hybrid PQC key exchange in place; signatures still classical.",
  C: "Fair - partial post-quantum protection.",
  D: "Poor - traffic is exposed to harvest-now-decrypt-later attacks.",
  F: "Critical - legacy TLS and no post-quantum protection.",
};

export default function ScanPage() {
  const { id } = useParams<{ id: string }>();
  const [scan, setScan] = useState<Scan | null>(null);
  const [cfg, setCfg] = useState<AppConfig | null>(null);
  const [err, setErr] = useState("");
  const [modal, setModal] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [cur, setCur] = useState<Currency>("usd");
  const [confirming, setConfirming] = useState(false);
  const [stalled, setStalled] = useState(false);
  const timer = useRef<any>(null);

  const load = useCallback(async () => {
    try {
      const s = await api<Scan>(`/api/scans/${id}`);
      setScan(s);
      setErr("");
      return s;
    } catch (e: any) {
      setErr(e.message);
      return null;
    }
  }, [id]);

  // initial: config, currency default, stripe return handling
  useEffect(() => {
    setCur(defaultCurrency());
    api<AppConfig>("/api/config").then((c) => { setCfg(c); setCur(defaultCurrency(c.providers)); }).catch(() => {});
    const q = new URLSearchParams(window.location.search);
    const sid = q.get("session_id");
    if (q.get("paid") === "stripe" && sid) {
      setConfirming(true);
      api(`/api/stripe/confirm?scan_id=${id}&session_id=${sid}`).catch(() => {}).finally(() => {
        window.history.replaceState({}, "", `/scan/${id}`);
        pollUntilUnlocked();
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // poll while scanning
  useEffect(() => {
    let stop = false;
    const tick = async () => {
      const s = await load();
      if (stop) return;
      if (!s || s.status === "queued" || s.status === "running") timer.current = setTimeout(tick, 1500);
    };
    tick();
    return () => { stop = true; clearTimeout(timer.current); };
  }, [load]);

  // after a payment: poll until the webhook/verify flips `unlocked`
  const pollUntilUnlocked = useCallback(async () => {
    setConfirming(true);
    setStalled(false);
    let ok = false;
    for (let i = 0; i < 40; i++) {
      const s = await load();
      if (s?.unlocked) { ok = true; break; }
      await new Promise((r) => setTimeout(r, 1500));
    }
    setConfirming(false);
    setStalled(!ok);
  }, [load]);

  const onPaid = () => { setModal(false); pollUntilUnlocked(); };

  if (err && !scan) {
    return (
      <main className="mx-auto max-w-xl px-5 py-24 text-center">
        <h1 className="text-2xl font-bold">Scan not found</h1>
        <p className="mt-2 text-slate-400">{err}</p>
        <Link href="/" className="btn-primary mt-6">Start a new scan</Link>
      </main>
    );
  }
  if (!scan) return <main className="px-5 py-24 text-center text-slate-400">Loading…</main>;

  if (scan.status === "queued" || scan.status === "running") {
    const { done, total } = scan.progress;
    const pct = total ? Math.round((done / total) * 100) : 6;
    return (
      <main className="mx-auto max-w-xl px-5 py-24 text-center">
        <div className="mx-auto mb-6 h-14 w-14 animate-spin rounded-full border-4 border-edge border-t-accent" />
        <h1 className="text-2xl font-bold">Scanning {scan.domain}</h1>
        <p className="mt-2 text-slate-300" aria-live="polite">{scan.stage || "Queued…"}</p>
        <div className="mt-6 h-2 overflow-hidden rounded-full bg-edge">
          <div className="h-full rounded-full bg-accent transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
        {total > 0 && <p className="mt-2 text-xs text-slate-500">{done} / {total} endpoints inspected</p>}
        <p className="mt-8 text-xs text-slate-500">Large domains can take up to a minute. You can keep this tab open.</p>
      </main>
    );
  }

  if (scan.status === "failed" || !scan.result) {
    return (
      <main className="mx-auto max-w-xl px-5 py-24 text-center">
        <h1 className="text-2xl font-bold">We couldn&apos;t complete this scan</h1>
        <p className="mt-2 text-slate-400">{scan.error || "Unknown error."}</p>
        <Link href="/" className="btn-primary mt-6">Try another domain</Link>
      </main>
    );
  }

  const r = scan.result;
  const s = r.summary;
  const unlocked = scan.unlocked;
  const openUnlock = () => cfg && setModal(true);
  const dl = (kind: "cbom.json" | "report.pdf", label: string) =>
    unlocked ? (
      <a href={`${API}/api/scans/${scan.id}/${kind}`} className="btn-primary" download>{label}</a>
    ) : (
      <button onClick={openUnlock} className="btn-ghost">🔒 {label}</button>
    );

  return (
    <main className="mx-auto max-w-6xl px-5 pb-16">
      {confirming && <div className="mb-4 rounded-xl border border-accent/50 bg-accent/10 px-4 py-3 text-sm">Confirming your payment… this usually takes a few seconds.</div>}
      {stalled && !unlocked && !confirming && (
        <div className="mb-4 rounded-xl border border-yellow-500/40 bg-yellow-500/10 px-4 py-3 text-sm text-yellow-100" role="status">
          We haven&apos;t received confirmation of your payment yet. Bank confirmations can take a few minutes: refresh this page
          shortly. If it still isn&apos;t unlocked, contact{" "}
          {LEGAL.email ? <a className="underline" href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a> : "support"} with this page&apos;s link
          and your payment receipt, and we&apos;ll sort it out or refund you.
        </div>
      )}
      {unlocked && !confirming && <div className="mb-4 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">✓ Full report unlocked. Bookmark this page — it&apos;s your report link.</div>}

      <Link href="/" className="mb-3 inline-block text-sm text-slate-400 hover:text-white">← Scan another domain</Link>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-extrabold">{r.domain}</h1>
          <p className="text-sm text-slate-400">
            Scanned {new Date(r.scanned_at).toLocaleString()} · {r.discovery.scanned} endpoints via Certificate Transparency
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => setDrawer(true)} className="btn-ghost">🛠 Remediation guide ({r.remediations.length})</button>
          {dl("cbom.json", "Download CBOM (JSON)")}
          {dl("report.pdf", "Download Executive PDF")}
        </div>
      </div>

      <section className="mt-6 grid gap-5 md:grid-cols-[320px_1fr]">
        <div className="card p-6 text-center">
          <ScoreGauge score={s.score} grade={s.grade} />
          <p className="mt-4 text-sm text-slate-300">{VERDICT[s.grade]}</p>
          <p className="mt-1 text-xs text-slate-500">Quantum Readiness Grade</p>
        </div>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 md:grid-cols-2 lg:grid-cols-4">
          {[
            ["Hybrid PQC key exchange", `${s.pqc_key_exchange}/${s.reachable}`, s.pqc_key_exchange === s.reachable ? "text-emerald-300" : "text-orange-300"],
            ["TLS 1.3", `${s.tls13}/${s.reachable}`, s.tls13 === s.reachable ? "text-emerald-300" : "text-red-300"],
            ["Critical / High", `${s.risk_counts.critical} / ${s.risk_counts.high}`, s.risk_counts.critical ? "text-red-300" : "text-slate-100"],
            ["PQ certificates", `${s.pq_certificates}/${s.reachable}`, "text-slate-100"],
          ].map(([k, v, c]) => (
            <div key={k} className="card p-4">
              <div className={`text-3xl font-extrabold ${c}`}>{v}</div>
              <div className="mt-1 text-xs text-slate-400">{k}</div>
            </div>
          ))}
          <div className="card col-span-2 p-4 text-sm text-slate-300 sm:col-span-4 md:col-span-2 lg:col-span-4">
            <b>What this means:</b> key exchange protects today&apos;s recorded traffic from future decryption and can be fixed now.
            Certificate signatures are still RSA/ECDSA across the public web (post-quantum certificates aren&apos;t broadly issued yet),
            so every site loses some points there; it&apos;s a planning item, not an emergency.
          </div>
        </div>
      </section>

      {r.discovery.warnings.length > 0 && (
        <p className="mt-4 rounded-lg border border-yellow-500/30 bg-yellow-500/5 px-4 py-2 text-xs text-yellow-200">
          ⚠ {r.discovery.warnings.join(" · ")}
        </p>
      )}

      <h2 className="mb-3 mt-8 text-xl font-bold">Endpoints</h2>
      <EndpointTable endpoints={r.endpoints} unlocked={unlocked} lockedCount={r.locked_count || 0} onUnlock={openUnlock} />
      {r.discovery.truncated && (
        <p className="mt-3 text-xs text-slate-500">
          {r.discovery.resolvable} resolvable hostnames were found; the {r.discovery.scanned} most prominent were scanned.
        </p>
      )}

      {drawer && <RemediationDrawer items={r.remediations} unlocked={unlocked} onClose={() => setDrawer(false)} onUnlock={() => { setDrawer(false); openUnlock(); }} />}
      {modal && cfg && <PricingModal scanId={scan.id} domain={scan.domain} cfg={cfg} cur={cur} setCur={setCur} onClose={() => setModal(false)} onPaid={onPaid} />}
    </main>
  );
}
