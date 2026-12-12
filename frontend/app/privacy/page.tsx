import type { Metadata } from "next";
import LegalPage, { Section, UL, ContactLine } from "@/components/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Privacy Policy - PQC Readiness Scanner" };

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy Policy"
      intro={`This policy explains what personal data ${LEGAL.company} (“we”) collects when you use ${LEGAL.product}, why, and what your choices are. We collect as little as we need to run scans and take payments.`}
    >
      <Section title="1. What we collect">
        <UL>
          <li>
            <b>Scan data:</b> the domain you enter, the subdomains discovered from public Certificate Transparency logs,
            and the technical results of the TLS handshakes (protocol, key-exchange group, certificate details, detected
            platform, grade and remediation items). This is information about public servers, not about you.
          </li>
          <li>
            <b>IP address:</b> the IP address of the request that started the scan, stored with the scan and used for
            abuse prevention and rate limiting.
          </li>
          <li>
            <b>Payment records:</b> when you pay, our payment provider tells us the payment reference, amount, currency,
            the scan it relates to and the email address you entered at checkout. We use the email to reconcile payments and
            answer support or refund requests.
          </li>
          <li>
            <b>Messages:</b> anything you send us when you contact support.
          </li>
        </UL>
        <p>We do not ask you to create an account, and we do not collect your name, phone number or address ourselves.</p>
      </Section>

      <Section title="2. Payments">
        <p>
          Payments are processed by <b>Razorpay</b> (INR and USD) and, where offered, <b>Stripe</b>. Your card, UPI, net-banking or other
          payment details are entered on their pages and are never received or stored by us. Their handling of your data is
          governed by their own privacy policies.
        </p>
      </Section>

      <Section title="3. How we use data">
        <UL>
          <li>to run the scan, show results and generate the CBOM and PDF;</li>
          <li>to take payment, unlock the report and handle refunds;</li>
          <li>to prevent abuse, enforce rate limits and keep the Service secure;</li>
          <li>to respond to your support requests and meet legal obligations.</li>
        </UL>
        <p>We do not sell your data and we do not use it for advertising or profiling.</p>
      </Section>

      <Section title="4. Cookies and tracking">
        <p>
          We do not set our own cookies and do not run analytics or advertising trackers on this site. Our payment providers
          may set cookies or use similar technologies on their checkout pages and scripts for payment security and fraud
          prevention.
        </p>
      </Section>

      <Section title="5. Who we share data with">
        <p>We use these service providers to run the Service, who process data on our behalf:</p>
        <UL>
          <li>hosting and delivery of the website and API (Vercel and Render);</li>
          <li>our database (Supabase / PostgreSQL);</li>
          <li>payment processing (Razorpay and, where offered, Stripe).</li>
        </UL>
        <p>
          To discover subdomains, we send the domain you submit to public Certificate Transparency search services (such as
          crt.sh and Certspotter). We may disclose data if required by law or to protect our rights and the security of the
          Service. Some providers are located outside your country, so your data may be transferred internationally.
        </p>
      </Section>

      <Section title="6. Access via scan link">
        <p>
          Scan results are not tied to an account. A scan can be opened by anyone who has its link, so please do not share the
          link publicly if you do not want others to see your results.
        </p>
      </Section>

      <Section title="7. Retention">
        <p>
          We keep scan results and payment records for as long as needed to provide the report, handle disputes and meet
          accounting and legal requirements. You can ask us to delete a scan or the data associated with your email at any
          time (see below); we will do so unless we must keep payment records by law.
        </p>
      </Section>

      <Section title="8. Your rights">
        <p>
          Depending on where you live, you may have the right to access, correct or delete your personal data, to object to
          or restrict some processing, and to complain to a data-protection authority. To exercise these rights, email us from
          the address you used at checkout (or include the scan link) at <ContactLine />. We will respond within a reasonable
          time and in any case within the period required by law.
        </p>
      </Section>

      <Section title="9. Security">
        <p>
          Scan links are long and unguessable, locked results are withheld on the server until payment is confirmed, and
          connections to the Service use HTTPS. No online service can be guaranteed to be perfectly secure.
        </p>
      </Section>

      <Section title="10. Children">
        <p>The Service is intended for businesses and professionals and is not directed to children under 18.</p>
      </Section>

      <Section title="11. Changes and contact">
        <p>
          We may update this policy; the &ldquo;last updated&rdquo; date above shows the current version. Contact:{" "}
          <ContactLine />
          {LEGAL.address ? <>. Address: {LEGAL.address}.</> : "."}
        </p>
      </Section>
    </LegalPage>
  );
}
