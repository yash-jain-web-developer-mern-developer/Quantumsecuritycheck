import ScanForm from "@/components/ScanForm";
import ScoreGauge from "@/components/ScoreGauge";
import PricingSection from "@/components/PricingSection";

const SAMPLE = [
  ["example.com", "TLS 1.3", "X25519MLKEM768", "ECDSA secp256r1", "medium"],
  ["www.example.com", "TLS 1.3", "X25519MLKEM768", "ECDSA secp256r1", "medium"],
  ["api.example.com", "TLS 1.3", "X25519", "RSA-2048", "high"],
  ["legacy.example.com", "TLS 1.2", "secp256r1", "RSA-2048", "critical"],
];
const RISK: Record<string, string> = {
  critical: "bg-red-500/15 text-red-300 border-red-500/40", high: "bg-orange-500/15 text-orange-300 border-orange-500/40",
  medium: "bg-yellow-500/15 text-yellow-200 border-yellow-500/40",
};

export default function Home() {
  return (
    <main>
      <section className="mx-auto max-w-4xl px-5 pb-16 pt-12 text-center">
        <span className="rounded-full border border-edge bg-panel px-3 py-1 text-xs text-slate-300">
          NIST PQC standards are final · &ldquo;harvest now, decrypt later&rdquo; is already happening
        </span>
        <h1 className="mt-5 text-4xl font-extrabold leading-tight sm:text-6xl">
          Is your encryption <span className="text-accent">quantum-safe</span>?
        </h1>
        <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-300">
          Scan your domain and subdomains for quantum-vulnerable RSA/ECC, get an A–F readiness grade, and export a
          compliance-ready Cryptographic Bill of Materials (CBOM).
        </p>
        <div className="mt-8"><ScanForm /></div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-5 sm:grid-cols-3">
        {[
          ["1 · Discover", "We find your subdomains from public Certificate Transparency logs - no access needed."],
          ["2 · Inspect", "Every endpoint gets a real TLS handshake offering hybrid ML-KEM groups: version, key exchange, certificate, platform."],
          ["3 · Fix & prove", "Copy-paste fixes for Cloudflare, Nginx, Apache & AWS, plus a CycloneDX 1.6 CBOM and executive PDF for auditors."],
        ].map(([t, d]) => (
          <div key={t} className="card p-5"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm text-slate-400">{d}</p></div>
        ))}
      </section>

      <section id="sample" className="mx-auto max-w-6xl px-5 py-16">
        <h2 className="text-3xl font-extrabold">Sample report</h2>
        <p className="mt-1 text-slate-400">Illustrative data. Your scan shows your real endpoints.</p>
        <div className="mt-6 grid gap-5 md:grid-cols-[300px_1fr]">
          <div className="card p-6"><ScoreGauge score={58} grade="D" /></div>
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-edge text-xs uppercase tracking-wide text-slate-400">
                <tr><th className="px-4 py-3">Domain</th><th className="px-4 py-3">TLS</th><th className="px-4 py-3">Key exchange</th><th className="px-4 py-3">Signature</th><th className="px-4 py-3">Risk</th></tr>
              </thead>
              <tbody>
                {SAMPLE.map(([d, t, k, s, r]) => (
                  <tr key={d} className="border-b border-edge/60">
                    <td className="px-4 py-3 font-medium">{d}</td>
                    <td className="px-4 py-3">{t}</td>
                    <td className="px-4 py-3 font-mono text-xs">{k}</td>
                    <td className="px-4 py-3 font-mono text-xs">{s}</td>
                    <td className="px-4 py-3"><span className={`rounded-full border px-2 py-0.5 text-xs font-semibold uppercase ${RISK[r]}`}>{r}</span></td>
                  </tr>
                ))}
                <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">🔒 + 11 more endpoints in the full report</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <PricingSection />
    </main>
  );
}
