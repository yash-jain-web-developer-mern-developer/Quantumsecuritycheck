import type { Metadata } from "next";
import LegalPage, { Section, UL, ContactLine } from "@/components/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Refund & Cancellation Policy - PQC Readiness Scanner" };

export default function Refund() {
  return (
    <LegalPage
      title="Refund & Cancellation Policy"
      intro={`${LEGAL.product} sells a digital report that is delivered immediately after payment. This policy explains when you can get your money back.`}
    >
      <Section title="1. What you are buying">
        <p>
          The Compliance Pass is a <b>one-time payment for one scan report</b>. There is no subscription, so there is
          nothing to cancel and you will not be charged again. You can run the free scan and see the grade, the root domain
          and a sample of endpoints before you decide to pay.
        </p>
      </Section>

      <Section title="2. When we refund">
        <p>We will refund the full amount if:</p>
        <UL>
          <li>
            <b>You were charged but the report did not unlock</b>, and we cannot fix it within 2 business days of you
            contacting us;
          </li>
          <li>
            <b>You were charged more than once</b> for the same scan (we refund the extra charges);
          </li>
          <li>
            <b>The Service failed to deliver the report</b>, for example the CBOM or PDF cannot be generated for a scan you
            paid for, and we cannot resolve it;
          </li>
          <li>
            <b>You contact us within 7 days of payment</b> because the report is materially different from what was
            described on the site (for example it does not contain the full results, CBOM and PDF), and we cannot correct
            this.
          </li>
        </UL>
      </Section>

      <Section title="3. When we do not refund">
        <UL>
          <li>
            you change your mind, or the grade or findings are not what you hoped for &mdash; the results reflect what was
            observed on your servers at the time of the scan;
          </li>
          <li>you entered the wrong domain, or the domain has few subdomains in public Certificate Transparency logs;</li>
          <li>you have used the report (downloaded the CBOM or PDF) and the Service worked as described;</li>
          <li>your account with the payment provider is charged fees or conversion costs that we do not control;</li>
          <li>the payment was not for the Service, or was made in breach of our Terms of Service.</li>
        </UL>
      </Section>

      <Section title="4. How to request a refund">
        <p>
          Email <ContactLine /> with the scan link (or the domain scanned), the email address used at checkout, and the
          payment reference from your receipt. We reply within 2 business days.
        </p>
      </Section>

      <Section title="5. How and when you are refunded">
        <p>
          Approved refunds are issued to the original payment method through the payment provider you used (Razorpay or Stripe). We initiate the
          refund within 3 business days of approval. After that, banks and card networks usually take{" "}
          <b>5&ndash;10 business days</b> to show the money in your account; this part depends on your bank. Refunds are made
          in the currency you paid. When a refund is issued, access to the unlocked report for that scan may be withdrawn.
        </p>
      </Section>

      <Section title="6. Cancellation">
        <p>
          Because the payment is one-time and the report is delivered instantly, there is no cancellation step after payment.
          If you close the payment window before paying, you are not charged. Plans described as &ldquo;coming soon&rdquo; are
          not offered and cannot be bought.
        </p>
      </Section>

      <Section title="7. Contact">
        <p>
          {LEGAL.company}{LEGAL.address ? `, ${LEGAL.address}` : ""} &middot; <ContactLine />
        </p>
      </Section>
    </LegalPage>
  );
}
