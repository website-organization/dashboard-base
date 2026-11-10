import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { FreelancersApi } from "./generated/apis/FreelancersApi";
import { ImportsApi } from "./generated/apis/ImportsApi";
import { ProgressApi } from "./generated/apis/ProgressApi";
import { TargetsApi } from "./generated/apis/TargetsApi";
import { JobsApi } from "./generated/apis/JobsApi";
import { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import { WebsiteApprovalApi } from "./generated/apis/WebsiteApprovalApi";
import { MailApi } from "./generated/apis/MailApi";
import { PaymentsApi } from "./generated/apis/PaymentsApi";
import { OfferSettingsApi } from "./generated/apis/OfferSettingsApi";
import { BillingSettingsApi } from "./generated/apis/BillingSettingsApi";
import { HostingApi } from "./generated/apis/HostingApi";
import { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { MockWebsitesApi } from "./generated/apis/MockWebsitesApi";
import { MockRunsApi } from "./generated/apis/MockRunsApi";
import { element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import { layout } from "./layout";
import { targetTable } from "./targets";
import { jobTable } from "./jobs";
import { previewReview } from "./review";
import { websiteTable } from "./websites";
import { mailTable } from "./mail";
import { freelancerTable } from "./freelancers";
import { paymentTable } from "./payments";
import { paymentReview } from "./payment-review";
import { offerSettings } from "./offer-settings";
import { billingSettings } from "./billing-settings";
import { hostingSettings } from "./hosting-settings";
import { configureTableState } from "./table-state";
import { adminNavigation } from "./navigation";
import { customerTable } from "./customers";
import { setupNavigation } from "./setup";
import { mockWebsites } from "./mock-websites";
import { mockRuns } from "./mock-runs";
import { importConfirmation } from "./import-toast";
import "../shared/style.css";
import "./style.css";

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
    const review = previewReview(new WebsiteInventoryApi(options), new WebsiteHealthApi(options), new WebsiteApprovalApi(options), () =>
      refreshWebsites(),
    );
    refreshWebsites = websiteTable(new WebsiteInventoryApi(options), new WebsiteHealthApi(options), review);
    const refreshTargets = targetTable(new TargetsApi(options));
    const refreshFreelancers = freelancerTable(new FreelancersApi(options), new ProgressApi(options), refreshTargets);
    const refreshJobs = jobTable(new JobsApi(options));
    const refreshMail = mailTable(new MailApi(options), new AdminCustomersApi(options));
    let refreshPayments = (): Promise<void> => Promise.resolve();
    const payments = new PaymentsApi(options);
    const reviewPayment = paymentReview(payments, async () => {
      await Promise.all([refreshPayments(), refreshFreelancers(), refreshJobs()]);
    });
    refreshPayments = paymentTable(payments, reviewPayment);
    const refreshOffer = offerSettings(new OfferSettingsApi(options));
    const refreshBilling = billingSettings(new BillingSettingsApi(options), refreshOffer);
    const refreshHosting = hostingSettings(new HostingApi(options));
    const refreshMockWebsites = mockWebsites(new MockWebsitesApi(options), refreshFreelancers);
    const refreshMockRuns = mockRuns(new MockRunsApi(options));
    const refreshCustomers = customerTable(new AdminCustomersApi(options), async () => {
      await Promise.all([refreshWebsites(), refreshTargets(), refreshJobs(), refreshMail()]);
    });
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
      refreshMockRuns(),
    ]);
  },
  (value) => {
    token = value;
  },
);
