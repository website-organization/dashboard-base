import type { WebsiteReviewApi } from "./generated/apis/WebsiteReviewApi";
import { element, onAction } from "../shared/elements";

export function previewReview(client: WebsiteReviewApi): void {
  const details = element("#review-details");
  const password = element<HTMLInputElement>("#review-password");
  const reveal = element<HTMLButtonElement>("#review-reveal");
  onAction("#review-request", async () => {
    details.hidden = true;
    password.value = "";
    password.type = "password";
    reveal.textContent = "Passwort anzeigen";
    const slug = element<HTMLInputElement>("#review-slug").value.trim();
    const credentials = await client.grantWebsiteReview({ slug });
    const link = element<HTMLAnchorElement>("#review-url");
    link.href = credentials.url;
    link.textContent = credentials.url;
    element<HTMLInputElement>("#review-username").value = credentials.username;
    password.value = credentials.password;
    element("#review-expiry").textContent = `Gültig bis ${new Date(credentials.expires_at).toLocaleString("de-DE", { timeZoneName: "short" })}`;
    details.hidden = false;
  });
  onAction("#review-reveal", () => {
    const visible = password.type === "password";
    password.type = visible ? "text" : "password";
    reveal.textContent = visible ? "Passwort verbergen" : "Passwort anzeigen";
    return Promise.resolve();
  });
  onAction("#review-copy", async () => {
    await navigator.clipboard.writeText(password.value);
    element("#notice").textContent = "Prüfpasswort kopiert.";
  });
}
