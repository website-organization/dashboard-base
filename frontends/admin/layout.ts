import { websiteLayout } from "./website-layout";
import { reviewLayout } from "./review-layout";
import { targetLayout } from "./target-layout";
import { freelancerLayout } from "./freelancer-layout";
import { jobLayout } from "./job-layout";
import { mailLayout } from "./mail-layout";
import { paymentLayout } from "./payment-layout";
import { setupLayout } from "./setup";
import { customerLayout } from "./customer-layout";
import { hostingLayout } from "./hosting-layout";
import { mockLayout } from "./mock-layout";

export const adminPanels = [
  { id: "targets", label: "Targets", content: targetLayout },
  { id: "websites", label: "Websites", content: websiteLayout + reviewLayout },
  { id: "customers", label: "Kunden", content: customerLayout },
  { id: "email", label: "E-Mail-Versand", content: mailLayout },
  { id: "freelancers", label: "Freelancer", content: freelancerLayout },
  { id: "payments", label: "Zahlungen", content: paymentLayout },
  { id: "jobs", label: "Aufträge", content: jobLayout },
  { id: "hosting", label: "Hostingserver", content: hostingLayout },
  { id: "setup", label: "Setup", content: setupLayout },
  { id: "tests", label: "Tests", content: mockLayout },
];

const tabs = adminPanels
  .map(
    ({ id, label }) =>
      `<button type="button" id="tab-${id}" role="tab" aria-controls="panel-${id}" aria-selected="false" tabindex="-1">${label}</button>`,
  )
  .join("");
const panels = adminPanels
  .map(({ id, content }) => `<div id="panel-${id}" role="tabpanel" aria-labelledby="tab-${id}" tabindex="0" hidden>${content}</div>`)
  .join("");

export const layout = `
<header><div><p class="eyebrow">Secret Webdesign · Administration</p><h1>Aus Kontakten werden Projekte.</h1></div>
<button id="logout" class="secondary" type="button">Abmelden</button></header><p id="notice" aria-live="polite"></p>
<nav aria-label="Admin-Bereiche"><div class="admin-tabs" role="tablist" aria-label="Verwaltung">${tabs}</div></nav>${panels}`;
