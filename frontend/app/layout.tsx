import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "PQReady - Post-Quantum Readiness Scanner & CBOM",
  description:
    "Scan your domains for quantum-vulnerable encryption, get an A-F quantum readiness grade, and export a CycloneDX CBOM.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">
        <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5">
          <Link href="/" className="flex items-center gap-2 text-lg font-bold">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-accent text-[13px] font-extrabold text-white">PQ</span>
            PQReady
          </Link>
          <nav className="flex gap-6 text-sm text-slate-300">
            <Link href="/#sample" className="hover:text-white">Sample report</Link>
            <Link href="/#pricing" className="hover:text-white">Pricing</Link>
          </nav>
        </header>
        {children}
        <footer className="mx-auto max-w-6xl px-5 py-12 text-xs text-slate-500">
          <p>
            Automated, external, point-in-time assessment of publicly reachable TLS endpoints. Not a substitute for a full
            cryptographic audit. Only scan domains you own or are authorised to assess.
          </p>
          <nav className="mt-4 flex flex-wrap gap-x-5 gap-y-2">
            <Link href="/terms" className="hover:text-slate-300">Terms of Service</Link>
            <Link href="/privacy" className="hover:text-slate-300">Privacy Policy</Link>
            <Link href="/refund" className="hover:text-slate-300">Refund &amp; Cancellation</Link>
          </nav>
        </footer>
      </body>
    </html>
  );
}
