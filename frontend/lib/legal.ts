// Operator details shown on the legal pages. Set these in the Vercel env vars
// (they are public by design - they appear on the page).
export const LEGAL = {
  product: "PQC Readiness Scanner",
  company: process.env.NEXT_PUBLIC_COMPANY_NAME || "PQC Readiness Scanner",
  address: process.env.NEXT_PUBLIC_COMPANY_ADDRESS || "",
  email: process.env.NEXT_PUBLIC_CONTACT_EMAIL || "",
  law: process.env.NEXT_PUBLIC_GOVERNING_LAW || "India",
  updated: "11 December 2026",
};
