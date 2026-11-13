import { element, showError } from "../shared/elements";
import { liveView } from "../shared/live-view";

type Refresh = () => Promise<void>;
type Views = {
  leads: Refresh;
  freelancers: Refresh;
  customers: Refresh;
  websites: Refresh;
  email: Refresh;
  jobs: Refresh;
  payments: Refresh;
  hosting: Refresh;
  unit: Refresh;
  interactive: Refresh;
  history: Refresh;
  catalog: Refresh;
  mock: Refresh;
  previewPassword: Refresh;
};

const business = [
  "customers",
  "targets",
  "lead_assignments",
  "website_builds",
  "update_requests",
  "domains",
  "invoices",
  "jobs",
  "customer_orders",
  "customer_subscriptions",
  "portal_requests",
  "portal_acceptances",
  "mail_deliveries",
];
const tests = ["jobs", "job_logs", "mock_runs", "mock_run_sites", "mock_browser_tasks", "mock_sites", "users", ...business];

export function connectAdminLive(views: Views): void {
  liveView({ element: element("#application"), tables: ["users"], refresh: views.freelancers, failed: showError });
  const bindings: [keyof Views, string, string[]][] = [
    ["leads", "#panel-leads", [...business, "users", "payments"]],
    ["freelancers", "#panel-freelancers", [...business, "users", "payments", "lead_decisions"]],
    ["customers", "#panel-customers", [...business, "mail_deliveries", "portal_acceptances", "website_health", "publications"]],
    ["websites", "#panel-websites", [...business, "website_health", "portal_acceptances", "hosting_servers", "publications"]],
    ["email", "#panel-email", ["mail_deliveries", "customers"]],
    ["jobs", "#panel-jobs", [...business, "job_logs", "job_attempts"]],
    ["payments", "#panel-payments", ["payments", "payment_reviews", "bank_transactions", "invoices", "mail_deliveries", "customers"]],
    ["hosting", "#panel-hosting", ["hosting_servers", "hosting_samples", "hosting_reservations", "customers", "hosting_metrics"]],
    ["unit", "#tests-panel-unit", tests],
    ["interactive", "#tests-panel-interactive", tests],
    ["history", "#tests-panel-e2e", tests],
    ["catalog", "#e2e-panel-catalog", tests],
    ["mock", "#e2e-panel-catalog", tests],
    ["previewPassword", "#setup-panel-admin", ["admin_preview_settings"]],
  ];
  for (const [name, selector, tables] of bindings) liveView({ element: element(selector), tables, refresh: views[name], failed: showError });
}
