"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function ScanForm() {
  const [domain, setDomain] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!domain.trim()) return;
    setBusy(true);
    setErr("");
    try {
      const r = await api<{ scan_id: string }>("/api/scans", { method: "POST", body: JSON.stringify({ domain }) });
      router.push(`/scan/${r.scan_id}`);
    } catch (e: any) {
      setErr(e.message || "Something went wrong");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto w-full max-w-2xl">
      <div className="flex flex-col gap-3 rounded-2xl border border-edge bg-panel p-2 shadow-2xl shadow-accent/10 sm:flex-row">
        <input
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
          placeholder="example.com"
          autoFocus
          spellCheck={false}
          autoCapitalize="none"
          aria-label="Domain to scan"
          className="min-w-0 flex-1 rounded-xl bg-transparent px-4 py-3 text-lg outline-none placeholder:text-slate-500"
        />
        <button className="btn-primary" disabled={busy || !domain.trim()}>
          {busy ? "Starting…" : "Scan Quantum Readiness"}
        </button>
      </div>
      {err && <p className="mt-3 text-sm text-red-400" role="alert">{err}</p>}
      <p className="mt-3 text-center text-xs text-slate-500">
        Free · no signup · results in about a minute · only public TLS data is read
      </p>
    </form>
  );
}
