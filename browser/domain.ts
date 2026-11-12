import type { Page } from "playwright";
import type { BrowserProof, BrowserTask } from "./protocol.js";
import { browserFailureCode } from "./failure-code.js";
import { screenshot } from "./session.js";

export async function configureDomain(page: Page, task: BrowserTask, proof: BrowserProof): Promise<void> {
  let failure = "DOMAIN_ORDER_LINK_UNAVAILABLE";
  try {
    await page.getByRole("link", { name: "Bestellung & Rechnung" }).click();
    failure = "DOMAIN_FORM_UNAVAILABLE";
    const form = page.locator('form[action$="/domain"]');
    await form.locator('[name="hostname"]').fill(`live-${task.slug}.bievjucs-websites.de`);
    await form.locator('[name="confirmed"]').check();
    failure = "DOMAIN_SAVE_NOT_CONFIRMED";
    const [saved] = await Promise.all([page.waitForNavigation(), form.getByRole("button", { name: "Domain speichern" }).click()]);
    if (saved?.status() !== 200) throw new Error("DOMAIN_SAVE_REJECTED");
    failure = "DOMAIN_DNS_CONTROL_UNAVAILABLE";
    await page.getByRole("button", { name: "DNS-Einträge prüfen" }).waitFor();
    failure = "DOMAIN_DNS_REQUEST_NOT_CONFIRMED";
    const [checked] = await Promise.all([page.waitForNavigation(), page.getByRole("button", { name: "DNS-Einträge prüfen" }).click()]);
    if (checked?.status() !== 200) throw new Error("DOMAIN_DNS_REQUEST_REJECTED");
    failure = "DOMAIN_DNS_RESULT_NOT_CONFIRMED";
    await page.getByText("Domainzuordnung und DNS-Ziel sind bestätigt.", { exact: false }).waitFor();
    proof.checks.push("real_dns_checked");
    await screenshot(page, proof, "domain-dns-verified");
  } catch (error) {
    throw new Error(browserFailureCode(error) ?? failure);
  }
}
