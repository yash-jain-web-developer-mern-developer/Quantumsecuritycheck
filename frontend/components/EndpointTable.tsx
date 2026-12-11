"use client";
import { Fragment, useState } from "react";
import type { Endpoint } from "@/lib/api";

export const RISK_STYLE: Record<string, string> = {
  critical: "bg-red-500/15 text-red-300 border-red-500/40",
  high: "bg-orange-500/15 text-orange-300 border-orange-500/40",
  medium: "bg-yellow-500/15 text-yellow-200 border-yellow-500/40",
  low: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  unreachable: "bg-slate-500/15 text-slate-300 border-slate-500/40",
};

export function RiskBadge({ risk }: { risk?: string | null }) {
  const r = risk || "unreachable";
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs font-semibold uppercase ${RISK_STYLE[r]}`}>
      {r === "unreachable" ? "No TLS" : r}
    </span>
  );
}

function Detail({ ep, unlocked }: { ep: Endpoint; unlocked: boolean }) {
  const c = ep.certificate;
  return (
    <div className="grid gap-5 bg-black/20 p-4 text-sm md:grid-cols-2">
      <dl className="space-y-1.5 text-slate-300">
        <div><dt className="inline text-slate-500">Cipher suite: </dt><dd className="inline font-mono">{ep.cipher}</dd></div>
        <div><dt className="inline text-slate-500">Handshake signature: </dt><dd className="inline font-mono">{ep.handshake_signature || "-"}</dd></div>
        <div><dt className="inline text-slate-500">Platform: </dt><dd className="inline">{ep.server.label}{ep.server.server_header ? ` (${ep.server.server_header})` : ""}</dd></div>
        {c && <>
          <div><dt className="inline text-slate-500">Certificate signature: </dt><dd className="inline font-mono">{c.signature_algorithm}</dd></div>
          <div><dt className="inline text-slate-500">Valid until: </dt><dd className="inline">{c.not_after?.slice(0, 10)} ({c.days_remaining}d)</dd></div>
          {unlocked ? <>
            <div><dt className="inline text-slate-500">Subject: </dt><dd className="inline font-mono break-all">{c.subject}</dd></div>
            <div><dt className="inline text-slate-500">Issuer: </dt><dd className="inline font-mono break-all">{c.issuer}</dd></div>
            {!!c.sans?.length && <div><dt className="inline text-slate-500">SANs: </dt><dd className="inline font-mono break-all">{c.sans.join(", ")}</dd></div>}
          </> : <div className="text-xs text-slate-500">🔒 Issuer, subject & SAN details are included in the full report.</div>}
        </>}
      </dl>
      <div>
        <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Findings</div>
        {ep.findings.length === 0 ? <p className="text-emerald-300">No issues found.</p> : (
          <ul className="space-y-2">
            {ep.findings.map((f) => (
              <li key={f.id}><RiskBadge risk={f.severity} /> <span className="ml-1 font-medium">{f.title}</span>
                <p className="mt-0.5 text-slate-400">{f.detail}</p></li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export default function EndpointTable({
  endpoints, unlocked, lockedCount, onUnlock,
}: { endpoints: Endpoint[]; unlocked: boolean; lockedCount: number; onUnlock: () => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const visible = endpoints.filter((e) => !e.locked);
  const locked = endpoints.filter((e) => e.locked);

  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="border-b border-edge text-xs uppercase tracking-wide text-slate-400">
            <tr>
              <th className="px-4 py-3">Domain</th><th className="px-4 py-3">TLS</th>
              <th className="px-4 py-3">Key exchange</th><th className="px-4 py-3">Signature</th>
              <th className="px-4 py-3">Risk</th><th />
            </tr>
          </thead>
          <tbody>
            {visible.map((ep) => {
              const isOpen = open === ep.hostname;
              return (
                <Fragment key={ep.hostname}>
                  <tr className="cursor-pointer border-b border-edge/60 hover:bg-white/[0.03]"
                    onClick={() => ep.reachable && setOpen(isOpen ? null : ep.hostname)}>
                    <td className="px-4 py-3 font-medium">{ep.hostname}</td>
                    {ep.reachable ? <>
                      <td className="px-4 py-3">
                        <span className={ep.tls_version !== "1.3" ? "font-semibold text-red-300" : ""}>TLS {ep.tls_version}</span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">
                        {ep.key_exchange.group}{" "}
                        {ep.key_exchange.pqc && <span className="ml-1 rounded bg-emerald-500/20 px-1.5 py-0.5 font-sans text-[10px] font-bold text-emerald-300">PQC</span>}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{ep.certificate?.key_algorithm || "-"}</td>
                    </> : <td colSpan={3} className="px-4 py-3 text-slate-500">{ep.error || "No TLS on port 443"}</td>}
                    <td className="px-4 py-3"><RiskBadge risk={ep.risk_level} /></td>
                    <td className="px-4 py-3 text-slate-500">{ep.reachable ? (isOpen ? "▲" : "▼") : ""}</td>
                  </tr>
                  {isOpen && <tr><td colSpan={6} className="border-b border-edge/60 p-0"><Detail ep={ep} unlocked={unlocked} /></td></tr>}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {locked.length > 0 && (
        <div className="relative border-t border-edge">
          <div className="blur-lock" aria-hidden>
            {locked.slice(0, 5).map((ep, i) => (
              <div key={i} className="grid grid-cols-[2fr_1fr_1.5fr_1.2fr_1fr] items-center gap-4 border-b border-edge/60 px-4 py-3.5">
                <span className="h-3 w-3/4 rounded bg-slate-500/50" /><span className="h-3 w-1/2 rounded bg-slate-500/40" />
                <span className="h-3 w-4/5 rounded bg-slate-500/40" /><span className="h-3 w-3/4 rounded bg-slate-500/40" />
                <RiskBadge risk={ep.risk_level} />
              </div>
            ))}
          </div>
          <div className="absolute inset-0 grid place-items-center bg-gradient-to-b from-ink/30 to-ink/90 p-4 text-center">
            <div>
              <div className="text-lg font-bold">🔒 {lockedCount} more endpoint{lockedCount === 1 ? "" : "s"} discovered</div>
              <p className="mx-auto mt-1 max-w-md text-sm text-slate-300">
                {(() => {
                  const c = locked.filter((l) => l.risk_level === "critical").length;
                  const h = locked.filter((l) => l.risk_level === "high").length;
                  return c || h ? `${c} critical and ${h} high-risk among them. ` : "";
                })()}
                Unlock every subdomain, certificate details, fix snippets, CBOM and PDF.
              </p>
              <button onClick={onUnlock} className="btn-primary mt-3">Unlock full report</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
