import type { AdminTestsApi } from "./generated/apis/AdminTestsApi";
import { element, onAction } from "../shared/elements";
import { sectionNavigation } from "./section-navigation";
import { testPanels } from "./test-layout";
import { activeTest, testReport } from "./test-report";
import { unitCatalog } from "./unit-catalog";

export function adminTests(client: AdminTestsApi): () => Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let pending: Promise<void> | undefined;
  const requests = new Map<string, string>();
  async function start(testIds: string[], suite: "unit" | "lead-flow" = "unit"): Promise<void> {
    const selection = JSON.stringify([suite, testIds]);
    const requestKey = requests.get(selection) ?? crypto.randomUUID().replaceAll("-", "");
    requests.set(selection, requestKey);
    await client.startAdminTest({ adminTestRunRequest: { suite, test_ids: new Set(testIds), request_key: requestKey, confirmed: true } });
    requests.delete(selection);
    await refresh();
  }
  async function load(): Promise<void> {
    const data = await client.getAdminTests();
    const active = data.runs.some(activeTest);
    const catalog = element("#unit-test-catalog");
    if (!catalog.children.length) {
      catalog.replaceChildren(...unitCatalog(data.unit_tests, start, failed));
    }
    element<HTMLButtonElement>("#unit-start").disabled = active;
    element<HTMLButtonElement>("#unit-start-all").disabled = active;
    element<HTMLButtonElement>("#lead-test-start").disabled = active || !data.e2e_ready;
    element("#lead-test-status").textContent = active
      ? "Ein Test läuft. Ergebnisse werden automatisch aktualisiert."
      : data.e2e_ready
        ? "Bereit für den isolierten E2E-Test."
        : "Der Browser-Prüfer ist noch nicht bereit.";
    for (const button of catalog.querySelectorAll<HTMLButtonElement>("button")) button.disabled = active;
    element("#unit-test-status").textContent = active ? "Ein Test läuft. Ergebnisse werden automatisch aktualisiert." : "Bereit.";
    for (const suite of ["unit", "lead-flow"] as const) {
      const reports = element(suite === "unit" ? "#unit-test-reports" : "#lead-test-reports");
      const expanded = new Set([...reports.querySelectorAll<HTMLDetailsElement>("details[open]")].map((item) => item.dataset.testRun));
      const previous = new Set([...reports.querySelectorAll<HTMLDetailsElement>("details")].map((item) => item.dataset.testRun));
      reports.replaceChildren(
        ...data.runs
          .filter((run) => run.suite === suite)
          .map((run, index) =>
            testReport(run, expanded.has(String(run.id)) || (!previous.has(String(run.id)) && index === 0), () => {
              void client
                .cancelAdminTest({ identifier: run.id, testCancellationRequest: { confirmed: true } })
                .then(refresh)
                .catch(failed);
            }),
          ),
      );
    }
    if (active || !data.e2e_ready) timer = setTimeout(() => void refresh().catch(failed), active ? 1000 : 5000);
  }
  function failed(error: unknown): void {
    element("#unit-test-status").textContent = error instanceof Error ? error.message : "Teststatus konnte nicht geladen werden.";
    element("#lead-test-status").textContent = element("#unit-test-status").textContent;
    timer = setTimeout(() => void refresh().catch(failed), 5000);
  }
  function refresh(): Promise<void> {
    if (pending) return pending;
    clearTimeout(timer);
    pending = load().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  sectionNavigation("tests", testPanels);
  onAction("#unit-refresh", refresh);
  onAction("#lead-test-refresh", refresh);
  onAction("#lead-test-start", () => start([], "lead-flow"));
  onAction("#unit-start", async () => {
    const selected = [...element("#unit-test-catalog").querySelectorAll<HTMLInputElement>("input:checked")].map((input) => input.value);
    if (!selected.length) throw new Error("Bitte mindestens einen Unit-Test auswählen.");
    await start(selected);
  });
  onAction("#unit-start-all", () =>
    start([...element("#unit-test-catalog").querySelectorAll<HTMLInputElement>("input")].map((input) => input.value)),
  );
  window.addEventListener("pagehide", () => clearTimeout(timer), { once: true });
  return refresh;
}
