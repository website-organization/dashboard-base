import type { MockWebsitesApi } from "./generated/apis/MockWebsitesApi";
import type { MockWebsiteCatalog } from "./generated/models/MockWebsiteCatalog";
import { element, onAction } from "../shared/elements";
import "./mock-websites.css";

export function mockWebsites(client: MockWebsitesApi, contactsChanged: () => Promise<void>): () => Promise<void> {
  function show(catalog: MockWebsiteCatalog): void {
    const list = element("#mock-websites");
    list.replaceChildren();
    for (const site of catalog.sites) {
      const item = document.createElement("li");
      const name = document.createElement("h3");
      name.textContent = site.name;
      const original = document.createElement("a");
      original.href = site.original_url;
      original.target = "_blank";
      original.rel = "noopener noreferrer";
      original.textContent = "Originalseite öffnen";
      const contact = document.createElement("p");
      contact.textContent = `Lead ${site.target_id} · Freelancer: ${site.freelancer_username ?? "Wird beim Teststart angelegt"}`;
      const domain = document.createElement("p");
      domain.textContent = `Vorgesehene Test-Livedomain: ${site.live_hostname}`;
      item.append(name, original, contact, domain);
      list.append(item);
    }
    element<HTMLButtonElement>("#mock-setup").hidden = catalog.configured;
    element("#mock-status").textContent = catalog.configured
      ? "Die beiden Testkontakte sind eingerichtet und ausschließlich dem eigenen Freelancer zugeordnet."
      : "Die Testzugänge werden bei der Einrichtung oder beim nächsten Teststart angelegt.";
  }
  async function refresh(): Promise<void> {
    show(await client.getMockWebsites());
  }
  onAction("#mock-refresh", refresh);
  onAction("#mock-setup", async () => {
    show(await client.setupMockWebsites({ body: {} }));
    await contactsChanged();
  });
  return refresh;
}
