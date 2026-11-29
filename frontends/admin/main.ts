import { connectAdminLive } from "./live";
import "./hosting.css";
import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { FreelancersApi } from "./generated/apis/FreelancersApi";
import { ImportsApi } from "./generated/apis/ImportsApi";
import { ProgressApi } from "./generated/apis/ProgressApi";
import { TargetsApi } from "./generated/apis/TargetsApi";
import { JobControlsApi } from "./generated/apis/JobControlsApi";
import { JobPlanningApi } from "./generated/apis/JobPlanningApi";
import { JobsApi } from "./generated/apis/JobsApi";
import { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import { PreviewDeletionApi } from "./generated/apis/PreviewDeletionApi";
import { MailApi } from "./generated/apis/MailApi";
import { PaymentsApi } from "./generated/apis/PaymentsApi";
import { OfferSettingsApi } from "./generated/apis/OfferSettingsApi";
import { BillingSettingsApi } from "./generated/apis/BillingSettingsApi";
import { HostingApi } from "./generated/apis/HostingApi";
import { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { MockWebsitesApi } from "./generated/apis/MockWebsitesApi";
import { MockRunsApi } from "./generated/apis/MockRunsApi";
import { AdminPreviewApi } from "./generated/apis/AdminPreviewApi";
import { previewPasswordSettings } from "./preview-password";
import { AdminTestsApi } from "./generated/apis/AdminTestsApi";
import { E2ETestsApi } from "./generated/apis/E2ETestsApi";
import { InteractiveTestsApi } from "./generated/apis/InteractiveTestsApi";
import { interactiveTests } from "./interactive-tests";
import { e2eHistory } from "./e2e-history";
import { e2eCatalog } from "./e2e-catalog";
import { element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import { layout } from "./layout";
import { targetTable } from "./targets";
import { jobTable } from "./jobs";
import { websiteDetails } from "./website-object";
import { websiteTable } from "./websites";
import { mailTable } from "./mail";
import { freelancerTable } from "./freelancers";
import { paymentTable } from "./payments";
import { offerSettings } from "./offer-settings";
import { billingSettings } from "./billing-settings";
import { hostingSettings } from "./hosting-settings";
import { configureTableState } from "./table-state";
import { adminNavigation } from "./navigation";
import { customerTable } from "./customers";
import { setupNavigation } from "./setup";
import { mockWebsites } from "./mock-websites";
import { importConfirmation } from "./import-toast";
import { adminTests } from "./tests";
import "../shared/style.css";
import "./style.css";
import "./jobs.css";

let token = "";
const options = { csrfToken: () => token };
const authentication = new AuthenticationApi(options);
const imports = new ImportsApi(options);

startLogin(
  authentication,
  "ADMIN",
  async (session) => {
    configureTableState(session.id);
    element("#application").innerHTML = layout;
    adminNavigation();
    setupNavigation();
    let refreshWebsites = (): Promise<void> => Promise.resolve();
    const inventory = new WebsiteInventoryApi(options);
    const targets = new TargetsApi(options);
    const customers = new AdminCustomersApi(options);
    const deletion = new PreviewDeletionApi(options);
    const details = (slug: string): Promise<void> =>
      websiteDetails({ inventory, targets, customers, deletion, changed: () => refreshWebsites() }, slug);
    refreshWebsites = websiteTable(inventory, targets, customers, details);
    const refreshTargets = targetTable(new TargetsApi(options));
    const refreshFreelancers = freelancerTable(new FreelancersApi(options), new ProgressApi(options), refreshTargets);
    const refreshJobs = jobTable({
      jobs: new JobsApi(options),
      controls: new JobControlsApi(options),
      planning: new JobPlanningApi(options),
      customers,
      targets,
      website: details,
    });
    const refreshMail = mailTable(new MailApi(options), new AdminCustomersApi(options));
    const refreshPayments = paymentTable(new PaymentsApi(options), new AdminCustomersApi(options), new MailApi(options));
    const refreshOffer = offerSettings(new OfferSettingsApi(options));
    const refreshBilling = billingSettings(new BillingSettingsApi(options), refreshOffer);
    const refreshHosting = hostingSettings(new HostingApi(options));
    const refreshMockWebsites = mockWebsites(new MockWebsitesApi(options), refreshFreelancers);
    const refreshPreviewPassword = previewPasswordSettings(new AdminPreviewApi(options));
    const refreshTests = adminTests(new AdminTestsApi(options));
    const refreshInteractiveTests = interactiveTests(new InteractiveTestsApi(options));
    const e2e = e2eHistory({ history: new E2ETestsApi(options), tests: new AdminTestsApi(options), websites: new MockRunsApi(options) });
    const refreshCatalog = e2eCatalog(new E2ETestsApi(options), e2e.open);
    const refreshCustomers = customerTable(new AdminCustomersApi(options), new TargetsApi(options), new MailApi(options), details);
    onAction("#refresh-targets", refreshFreelancers);
    onAction("#upload", async () => {
      const file = element<HTMLInputElement>("#csv").files?.[0];
      if (!file) throw new Error("Bitte eine CSV-Datei auswählen.");
      const result = await imports.importTargets({ file });
      importConfirmation(result.imported);
      element<HTMLInputElement>("#csv").value = "";
      await Promise.all([refreshFreelancers(), refreshJobs()]);
    });
    onAction("#logout", async () => {
      await authentication.logout();
      location.reload();
    });
    connectAdminLive({
      leads: refreshTargets,
      freelancers: refreshFreelancers,
      customers: refreshCustomers,
      websites: refreshWebsites,
      email: refreshMail,
      jobs: refreshJobs,
      payments: refreshPayments,
      hosting: refreshHosting,
      unit: refreshTests,
      interactive: refreshInteractiveTests,
      history: e2e.refresh,
      catalog: refreshCatalog,
      mock: refreshMockWebsites,
      previewPassword: refreshPreviewPassword,
    });
    await Promise.all([
      refreshFreelancers(),
      refreshJobs(),
      refreshWebsites(),
      refreshMail(),
      refreshPayments(),
      refreshOffer(),
      refreshBilling(),
      refreshHosting(),
      refreshCustomers(),
      refreshMockWebsites(),
      refreshTests(),
      refreshInteractiveTests(),
      e2e.refresh(),
      refreshCatalog(),
      refreshPreviewPassword(),
    ]);
  },
  (value) => {
    token = value;
  },
);
