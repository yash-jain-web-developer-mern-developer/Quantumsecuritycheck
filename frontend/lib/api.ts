export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data as T;
}

export type Endpoint = {
  locked?: boolean;
  masked_hostname?: string;
  hostname: string;
  reachable: boolean;
  error?: string;
  tls_version?: string;
  cipher?: string;
  key_exchange: { group: string | null; pqc: boolean; hybrid: boolean };
  handshake_signature?: string;
  certificate?: {
    subject?: string; issuer?: string | null; not_after?: string; days_remaining?: number;
    key_algorithm?: string; signature_algorithm?: string; pq_signature?: boolean; sans?: string[];
  } | null;
  server: { label: string; platform: string; server_header?: string };
  risk_level: "critical" | "high" | "medium" | "low" | "unreachable";
  score: number | null;
  findings: { id: string; severity: string; title: string; detail: string }[];
};

export type Remediation = {
  id: string; severity: string; title: string; summary: string; platform_label: string;
  applies_to: string[]; applies_hidden?: number; steps: string[];
  snippets: { label: string; language: string; code: string }[]; snippets_locked?: boolean;
};

export type Scan = {
  id: string; domain: string; status: "queued" | "running" | "done" | "failed"; stage: string;
  progress: { done: number; total: number }; unlocked: boolean; plan: string | null; error: string | null;
  result: null | {
    domain: string; scanned_at: string; locked_count?: number;
    discovery: { source: string; ct_names_found: number; resolvable: number; scanned: number; truncated: boolean; warnings: string[] };
    summary: {
      score: number; grade: string; total: number; reachable: number; unreachable: number;
      pqc_key_exchange: number; tls13: number; pq_certificates: number;
      risk_counts: Record<string, number>;
    };
    endpoints: Endpoint[]; remediations: Remediation[];
  };
};

export type AppConfig = {
  plans: Record<string, { name: string; inr: number; usd: number; mode: string; available: boolean }>;
  providers: { stripe: boolean; razorpay: boolean; razorpay_usd?: boolean; mock: boolean };
  free_endpoints: number;
};
