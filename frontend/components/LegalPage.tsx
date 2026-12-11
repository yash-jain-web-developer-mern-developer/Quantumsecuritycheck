import Link from "next/link";
import { LEGAL } from "@/lib/legal";

export function ContactLine() {
  return LEGAL.email ? (
    <a className="text-accent underline" href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a>
  ) : (
    <span className="rounded bg-red-500/20 px-1 text-red-300">[contact email not configured]</span>
  );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-8">
      <h2 className="text-xl font-bold text-white">{title}</h2>
      <div className="mt-2 space-y-3 text-sm leading-relaxed text-slate-300">{children}</div>
    </section>
  );
}

export function UL({ children }: { children: React.ReactNode }) {
  return <ul className="list-disc space-y-1.5 pl-5">{children}</ul>;
}

export default function LegalPage({ title, intro, children }: { title: string; intro?: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto max-w-3xl px-5 pb-16 pt-6">
      <div className="card p-6 sm:p-10">
        <h1 className="text-3xl font-extrabold">{title}</h1>
        <p className="mt-1 text-xs text-slate-500">Last updated: {LEGAL.updated}</p>
        {intro && <p className="mt-4 text-sm leading-relaxed text-slate-300">{intro}</p>}
        {children}
        <div className="mt-10 flex flex-wrap gap-4 border-t border-edge pt-5 text-xs text-slate-400">
          <Link href="/terms" className="hover:text-white">Terms of Service</Link>
          <Link href="/privacy" className="hover:text-white">Privacy Policy</Link>
          <Link href="/refund" className="hover:text-white">Refund &amp; Cancellation Policy</Link>
        </div>
      </div>
    </main>
  );
}
