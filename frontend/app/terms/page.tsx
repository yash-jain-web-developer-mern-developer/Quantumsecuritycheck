import type { Metadata } from "next";
import LegalPage, { Section, UL, ContactLine } from "@/components/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Terms of Service - PQC Readiness Scanner" };

export default function Terms() {
  return (
    <LegalPage
      title="Terms of Service"
      intro={`These terms govern your use of ${LEGAL.product} (the "Service"), operated by ${LEGAL.company}${LEGAL.address ? `, ${LEGAL.address}` : ""} ("we", "us"). By using the Service or paying for a report you agree to them. If you do not agree, do not use the Service.`}
    >
      <Section title="1. What the Service does">
        <p>
          The Service performs an automated, external, point-in-time assessment of publicly reachable TLS endpoints for a
          domain you submit. It discovers subdomains from public Certificate Transparency logs, performs TLS handshakes,
          records the protocol version, key-exchange group, certificate details and detected platform, and produces a
          readiness grade, remediation guidance, a CycloneDX CBOM file and a PDF report.
        </p>
      </Section>

      <Section title="2. Authorised use only">
        <p>You may only scan domains that you own or are explicitly authorised to assess. You agree not to:</p>
        <UL>
          <li>scan domains or systems on behalf of others without their permission;</li>
          <li>use the Service to disrupt, overload or attack any system, or to circumvent the rate limits we apply;</li>
          <li>attempt to access locked report content, other users&rsquo; scans, or our systems without payment or authorisation;</li>
          <li>use the Service in breach of applicable law.</li>
        </UL>
        <p>
          The Service only opens ordinary TLS connections to public hosts and does not exploit vulnerabilities. You are
          responsible for ensuring you have the right to scan the domain you enter. We may refuse, limit or block scans
          and suspend access at our discretion, including to prevent abuse.
        </p>
      </Section>

      <Section title="3. Free scan and paid report">
        <p>
          A free scan shows the root domain and a limited number of subdomains; the remaining results are masked. A
          one-time payment (the &ldquo;Compliance Pass&rdquo;, at the price shown at checkout) unlocks the full results,
          remediation snippets, the CBOM JSON and the PDF report <b>for that single scan</b>. It is not a subscription and
          does not renew. Plans described as &ldquo;coming soon&rdquo; are not offered and cannot be purchased.
        </p>
        <p>
          Prices are shown in INR (processed by Razorpay) or USD (processed by Stripe) and may change for future
          purchases; the price shown at checkout is the price you pay. Taxes, where applicable, are your responsibility
          unless shown at checkout. Payments are handled entirely by our payment providers; we do not receive or store your
          card or bank details.
        </p>
      </Section>

      <Section title="4. Access to your report">
        <p>
          Each scan is identified by a long, unguessable link. <b>Anyone who has the link can view that scan, and can
          download the reports if it has been unlocked.</b> Treat the link like a password and share it only with people you
          trust. We cannot tell who is holding a link.
        </p>
      </Section>

      <Section title="5. No guarantee; limits of the assessment">
        <p>
          Results reflect what was observable from our scanner at the moment of the scan. They may differ from what other
          clients, networks, regions or load-balancer nodes see, may miss hosts that are not in public Certificate
          Transparency logs, and may change at any time. The A&ndash;F grade is an indicative score produced by our own
          method; it is not a certification, an audit, a compliance attestation, or legal or security advice. A good grade
          does not mean you are secure or compliant, and a poor grade does not mean you are vulnerable to attack today.
          Remediation snippets are generic examples: review and test them before applying them to production.
        </p>
      </Section>

      <Section title="6. Intellectual property">
        <p>
          We own the Service, its software and its report templates. When your scan is unlocked you may use the report,
          CBOM and PDF for your own internal and customer-facing compliance purposes. You may not resell the Service or
          scrape or reverse-engineer it.
        </p>
      </Section>

      <Section title="7. Availability">
        <p>
          We aim to keep the Service available but provide it &ldquo;as is&rdquo; and &ldquo;as available&rdquo;, without
          warranty of uninterrupted or error-free operation. Third-party data sources (such as Certificate Transparency log
          search services) may be slow or unavailable, which can reduce the number of subdomains found.
        </p>
      </Section>

      <Section title="8. Disclaimer and limitation of liability">
        <p>
          To the fullest extent permitted by law, we disclaim all implied warranties, including merchantability, fitness for
          a particular purpose and non-infringement. We are not liable for indirect, incidental, special or consequential
          damages, or for loss of profits, data or business, arising from your use of the Service or reliance on a report.
          Our total liability for any claim relating to the Service is limited to the amount you paid for the scan that
          gave rise to the claim. Nothing in these terms excludes liability that cannot be excluded by law.
        </p>
      </Section>

      <Section title="9. Refunds">
        <p>Refunds are governed by our Refund &amp; Cancellation Policy, which forms part of these terms.</p>
      </Section>

      <Section title="10. Changes, termination and governing law">
        <p>
          We may update these terms; the &ldquo;last updated&rdquo; date above shows the current version, and continued use
          after a change means you accept it. We may suspend or end access for breach of these terms. These terms are
          governed by the laws of {LEGAL.law}, and the courts of {LEGAL.law} have jurisdiction, subject to any mandatory
          consumer protections that apply to you.
        </p>
      </Section>

      <Section title="11. Contact">
        <p>Questions about these terms: <ContactLine /></p>
      </Section>
    </LegalPage>
  );
}
