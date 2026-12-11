"use client";
import { useEffect, useState } from "react";
import type { Remediation } from "@/lib/api";
import { RiskBadge } from "./EndpointTable";

function CodeBlock({ label, code }: { label: string; code: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-edge bg-black/40">
      <div className="flex items-center justify-between border-b border-edge px-3 py-1.5 text-xs text-slate-400">
        <span>{label}</span>
        <button
          className="rounded px-2 py-0.5 hover:bg-white/10 hover:text-white"
          onClick={() => { navigator.clipboard.writeText(code); setDone(true); setTimeout(() => setDone(false), 1500); }}
        >{done ? "Copied ✓" : "Copy"}</button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed text-slate-200">{code}</pre>
    </div>
  );
}

export default function RemediationDrawer({
  items, unlocked, onClose, onUnlock,
}: { items: Remediation[]; unlocked: boolean; onClose: () => void; onUnlock: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/60" onClick={onClose} role="dialog" aria-modal="true">
      <aside className="h-full w-full max-w-2xl overflow-y-auto border-l border-edge bg-ink p-6" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold">Automated remediation guide</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-white" aria-label="Close">✕</button>
        </div>
        <p className="mt-1 text-sm text-slate-400">Pre-written fixes mapped to the platforms we detected. Copy, apply, re-scan.</p>

        {items.length === 0 && <p className="mt-8 text-emerald-300">Nothing to fix. 🎉</p>}
        <div className="mt-5 space-y-5">
          {items.map((r) => (
            <section key={r.id} className="card p-4">
              <div className="flex flex-wrap items-center gap-2">
                <RiskBadge risk={r.severity} />
                <span className="rounded border border-edge px-2 py-0.5 text-xs text-slate-400">{r.platform_label}</span>
              </div>
              <h3 className="mt-2 font-semibold">{r.title}</h3>
              <p className="mt-1 text-sm text-slate-400">{r.summary}</p>
              <p className="mt-2 text-xs text-slate-500">
                Applies to: {r.applies_to.slice(0, 6).join(", ")}
                {r.applies_to.length > 6 && ` +${r.applies_to.length - 6} more`}
                {!!r.applies_hidden && ` ${r.applies_to.length ? "+" : ""}${r.applies_hidden} locked endpoint${r.applies_hidden > 1 ? "s" : ""}`}
              </p>
              <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm text-slate-300">
                {r.steps.map((s) => <li key={s}>{s}</li>)}
              </ol>
              {unlocked
                ? r.snippets.map((s) => <CodeBlock key={s.label} label={s.label} code={s.code} />)
                : (
                  <div className="relative mt-3 overflow-hidden rounded-lg border border-edge">
                    <pre aria-hidden className="blur-lock p-3 font-mono text-xs text-slate-300">{"server {\n  listen 443 ssl;\n  ssl_protocols TLSv1.2 TLSv1.3;\n  ssl_ecdh_curve ••••••••••••••:X25519;\n}"}</pre>
                    <div className="absolute inset-0 grid place-items-center bg-ink/60">
                      <button onClick={onUnlock} className="btn-primary py-2 text-sm">🔒 Unlock copy-paste snippets</button>
                    </div>
                  </div>
                )}
            </section>
          ))}
        </div>
      </aside>
    </div>
  );
}
