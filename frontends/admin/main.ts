import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { FreelancersApi } from "./generated/apis/FreelancersApi";
import { ImportsApi } from "./generated/apis/ImportsApi";
import { ProgressApi } from "./generated/apis/ProgressApi";
import { TargetsApi } from "./generated/apis/TargetsApi";
import { JobsApi } from "./generated/apis/JobsApi";
import { WebsiteReviewApi } from "./generated/apis/WebsiteReviewApi";
import { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import { WebsiteApprovalApi } from "./generated/apis/WebsiteApprovalApi";
import { MailApi } from "./generated/apis/MailApi";
import { cell, element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import { layout } from "./layout";
import { targetTable } from "./targets";
import { jobTable } from "./jobs";
import { previewReview } from "./review";
import { websiteTable } from "./websites";
import { mailTable } from "./mail";
import "../shared/style.css";

let token = "";
const options = { csrfToken: () => token };
const authentication = new AuthenticationApi(options);
const freelancers = new FreelancersApi(options);
const progress = new ProgressApi(options);
const imports = new ImportsApi(options);

startLogin(
  authentication,
  "ADMIN",
  async () => {
    element("#application").innerHTML = layout;
    let refreshWebsites = (): Promise<void> => Promise.resolve();
    const review = previewReview(new WebsiteReviewApi(options), new WebsiteHealthApi(options), new WebsiteApprovalApi(options), () =>
      refreshWebsites(),
    );
    refreshWebsites = websiteTable(new WebsiteInventoryApi(options), new WebsiteHealthApi(options), review);
    const refreshTargets = targetTable(new TargetsApi(options));
    const refreshJobs = jobTable(new JobsApi(options));
    const refreshMail = mailTable(new MailApi(options), new JobsApi(options));
    async function refreshFreelancers(): Promise<void> {
      const [credentials, statistics] = await Promise.all([freelancers.listFreelancers(), progress.getProgress()]);
      const body = element<HTMLTableSectionElement>("#freelancers");
      body.replaceChildren();
      const selector = element<HTMLSelectElement>("#freelancer-filter");
      const current = selector.value;
      selector.replaceChildren(new Option("Alle", ""));
      for (const freelancer of credentials) {
        selector.add(new Option(freelancer.username, String(freelancer.id)));
        const counts = statistics.find((entry) => entry.id === freelancer.id);
        const row = body.insertRow();
        for (const value of [
          freelancer.username,
          freelancer.password,
          counts?.assigned,
          counts?.processed,
          counts?.contacted,
          counts?.approved,
          counts?.paid,
          `${counts?.commission_eur ?? 0} €`,
        ])
          cell(row, value);
      }
      selector.value = current;
    }
    onAction("#create-freelancer", async () => {
      await freelancers.createFreelancer();
      await refreshFreelancers();
    });
    onAction("#upload", async () => {
      const file = element<HTMLInputElement>("#csv").files?.[0];
      if (!file) throw new Error("Bitte eine CSV-Datei auswählen.");
      const result = await imports.importTargets({ file });
      element("#import-result").textContent = `${result.imported} Kontakte importiert.`;
      await Promise.all([refreshTargets(), refreshFreelancers(), refreshJobs()]);
    });
    onAction("#logout", async () => {
      await authentication.logout();
      location.reload();
    });
    await Promise.all([refreshTargets(), refreshFreelancers(), refreshJobs(), refreshWebsites(), refreshMail()]);
  },
  (value) => {
    token = value;
  },
);
