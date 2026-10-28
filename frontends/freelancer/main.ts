import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { LeadsApi } from "./generated/apis/LeadsApi";
import { startLeadWorkspace } from "./lead-workspace";
import { element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import "../shared/style.css";
import "./style.css";

let token = "";
const options = { csrfToken: () => token };
const authentication = new AuthenticationApi(options);
const leads = new LeadsApi(options);

startLogin(
  authentication,
  "FREELANCER",
  async (session) => {
    element("#application").innerHTML = `<header><div><p class="eyebrow">Secret Webdesign · Freelancer</p>
      <h1>Ihr nächster guter Kontakt.</h1><p id="username"></p></div>
      <button id="logout" class="secondary" type="button">Abmelden</button></header>
      <p id="notice" aria-live="polite"></p><div id="metrics" class="metrics"></div>
      <div id="lead-workspace"><p id="draft-count" aria-live="polite"></p>
      <div class="lead-desktop"><div class="actions">
      <button id="save-leads" type="button" disabled>Änderungen speichern</button>
      <button id="reserve-desktop" class="secondary" type="button">10 neue Leads</button>
      <span>Bis zu zehn offene Kontakte gleichzeitig.</span></div>
      <p class="lead-consent">„E-Mail zugestimmt“ dokumentiert die ausdrückliche Zustimmung zum Versand.
      Ohne Medienangabe werden keine Medien freigegeben.</p><div id="desktop-leads"></div></div>
      <div id="mobile-leads" class="lead-mobile"></div></div>`;
    element("#username").textContent = session.username;
    onAction("#logout", async () => {
      await authentication.logout();
      location.reload();
    });
    await startLeadWorkspace(leads);
  },
  (value) => {
    token = value;
  },
);
