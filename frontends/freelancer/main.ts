import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { LeadsApi } from "./generated/apis/LeadsApi";
import { element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import "../shared/style.css";

let token = "";
const options = { csrfToken: () => token };
const authentication = new AuthenticationApi(options);
const leads = new LeadsApi(options);
const statuses = ["NOT_CALLED", "EMAIL_APPROVED", "REJECTED", "UNREACHABLE", "NOT_SUITABLE"] as const;

startLogin(
  authentication,
  "FREELANCER",
  async (session) => {
    element("#application").innerHTML = `<header><div><p class="eyebrow">Secret Webdesign · Freelancer</p><h1>Ihr nächster guter Kontakt.</h1>
    <p id="username"></p></div><button id="logout" class="secondary" type="button">Abmelden</button></header>
    <p id="notice" aria-live="polite"></p><div id="metrics" class="metrics"></div>
    <div class="actions"><button id="reserve" type="button">Verfügbare Leads zuteilen</button>
    <span>Bis zu zehn offene Kontakte gleichzeitig.</span></div><div id="leads" class="cards"></div>`;
    element("#username").textContent = session.username;
    let revision = 0;
    async function refresh(): Promise<void> {
      const requested = ++revision;
      const records = await leads.listLeads();
      if (requested !== revision) return;
      const metrics = [
        ["Zugewiesen", records.length],
        ["Bearbeitet", records.filter((row) => row.telephone_status !== "NOT_CALLED").length],
        ["Kontaktiert", records.filter((row) => ["EMAIL_APPROVED", "REJECTED", "NOT_SUITABLE"].includes(row.telephone_status)).length],
        ["Zahlende Neukunden", records.filter((row) => row.paid).length],
        ["Provision", `${records.filter((row) => row.paid).length * 50} €`],
      ];
      element("#metrics").replaceChildren();
      for (const [label, value] of metrics) {
        const item = document.createElement("div");
        item.className = "metric";
        const strong = document.createElement("strong");
        strong.textContent = String(value);
        item.append(strong, String(label));
        element("#metrics").append(item);
      }
      element("#leads").replaceChildren();
      for (const lead of records) {
        const card = document.createElement("section");
        card.innerHTML = `<h2></h2><p class="contact"></p><p class="url"></p><p class="email"></p><p class="phone"></p>
        <form id="lead-${lead.id}"><label for="status-${lead.id}">Anrufstatus</label><select id="status-${lead.id}"></select>
        <label>E-Mail-Versand ausdrücklich erlaubt
        <input id="consent-${lead.id}" type="checkbox" /></label>
        <label>Erlaubte Mediennutzung<textarea id="media-${lead.id}" maxlength="4000"></textarea></label>
        <button type="submit">Status speichern</button></form>`;
        const set = (selector: string, value: string): void => {
          const node = card.querySelector(selector);
          if (node) node.textContent = value;
        };
        set("h2", `Kontakt ${lead.id}`);
        set(".contact", lead.contact_person);
        set(".url", lead.url);
        set(".email", lead.email);
        set(".phone", lead.phone_number);
        element("#leads").append(card);
        const selector = element<HTMLSelectElement>(`#status-${lead.id}`);
        for (const status of statuses) selector.add(new Option(status, status));
        selector.value = lead.telephone_status;
        element<HTMLInputElement>(`#consent-${lead.id}`).checked = lead.email_approved;
        element<HTMLTextAreaElement>(`#media-${lead.id}`).value = lead.media_consent ?? "";
        onAction(`#lead-${lead.id}`, async () => {
          await leads.changeLeadStatus({
            targetId: lead.id,
            leadStatusRequest: {
              status: statuses.find((value) => value === selector.value) ?? "NOT_CALLED",
              consent: element<HTMLInputElement>(`#consent-${lead.id}`).checked,
              media_consent: element<HTMLTextAreaElement>(`#media-${lead.id}`).value,
            },
          });
          await refresh();
        });
      }
      if (!records.length) element("#leads").textContent = "Noch keine Kontakte zugewiesen. Fordern Sie verfügbare Leads an.";
    }
    onAction("#reserve", async () => {
      await leads.reserveLeads();
      await refresh();
    });
    onAction("#logout", async () => {
      await authentication.logout();
      location.reload();
    });
    await refresh();
  },
  (value) => {
    token = value;
  },
);
