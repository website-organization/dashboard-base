import type { AdminTestsApi } from "./generated/apis/AdminTestsApi";
import { element, onAction } from "../shared/elements";
import { sectionNavigation } from "./section-navigation";
import { testPanels } from "./test-layout";
import { activeTest, testStatus } from "./test-report";
import { unitCatalog } from "./unit-catalog";
import { unitPanels } from "./unit-layout";
import { unitActive, unitHistoryPage, unitReports } from "./unit-history";

export function adminTests(client: AdminTestsApi): () => Promise<void> {
  let pending: Promise<void> | undefined;
  let repeat = false;
  let page = 1;
  let reportsVersion = "";
  let catalogVersion = "";
  const requests = new Map<string, string>();
  async function start(testIds: string[]): Promise<void> {
    const selection = JSON.stringify(testIds);
    const requestKey = requests.get(selection) ?? crypto.randomUUID().replaceAll("-", "");
    requests.set(selection, requestKey);
    await client.startAdminTest({ adminTestRunRequest: { suite: "unit", test_ids: new Set(testIds), request_key: requestKey, confirmed: true } });
    requests.delete(selection);
    await refresh();
  }
  async function load(): Promise<void> {
    const requestedPage = page;
    const [data, history] = await Promise.all([client.getAdminTests(), client.getAdminUnitHistory({ page, pageSize: 10 })]);
    const active = data.runs.some(activeTest) || history.active.length > 0;
    const catalog = element("#unit-test-catalog");
    const signature = JSON.stringify(data.unit_tests);
    if (signature !== catalogVersion) {
      const selected = new Set([...catalog.querySelectorAll<HTMLInputElement>("input:checked")].map((input) => input.value));
      catalog.replaceChildren(...unitCatalog(data.unit_tests, start, failed));
      if (catalogVersion) {
        for (const input of catalog.querySelectorAll<HTMLInputElement>("input")) input.checked = selected.has(input.value);
      }
      catalogVersion = signature;
    }
    element<HTMLButtonElement>("#unit-start").disabled = active;
    element<HTMLButtonElement>("#unit-start-all").disabled = active;
    for (const button of catalog.querySelectorAll<HTMLButtonElement>("button")) button.disabled = active;
    const latest = data.runs.find((run) => run.suite === "unit" && !activeTest(run));
    element("#unit-test-status").textContent =
      (active ? "Ein Test läuft. Ergebnisse werden automatisch aktualisiert." : "Bereit.") +
      (latest ? ` Letzter beendeter Unit-Testlauf: #${latest.id} · ${testStatus(latest.status)}.` : "");
    unitActive(history.active, () => void openActive().catch(failed), cancel);
    if (requestedPage === page) {
      const version = JSON.stringify(history.items);
      if (version !== reportsVersion) {
        unitReports(history.items, cancel);
        reportsVersion = version;
      }
      unitHistoryPage(history);
    }
  }
  function cancel(identifier: number): void {
    void client
      .cancelAdminTest({ identifier, testCancellationRequest: { confirmed: true } })
      .then(refresh)
      .catch(failed);
  }
  async function openActive(): Promise<void> {
    page = 1;
    element<HTMLButtonElement>("#unit-tab-history").click();
    await refresh();
    element("#unit-test-reports summary").focus();
    element("#unit-history-title").scrollIntoView();
  }
  function failed(error: unknown): void {
    element("#unit-test-status").textContent = error instanceof Error ? error.message : "Teststatus konnte nicht geladen werden.";
  }
  function refresh(): Promise<void> {
    if (pending) {
      repeat = true;
      return pending;
    }
    pending = (async () => {
      do {
        repeat = false;
        await load();
      } while (repeat);
    })().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  sectionNavigation("tests", testPanels);
  sectionNavigation("unit", unitPanels);
  onAction("#unit-history-previous", async () => {
    page = Math.max(1, page - 1);
    await refresh();
  });
  onAction("#unit-history-next", async () => {
    page += 1;
    await refresh();
  });
  onAction("#unit-refresh", refresh);
  onAction("#unit-start", async () => {
    const selected = [...element("#unit-test-catalog").querySelectorAll<HTMLInputElement>("input:checked")].map((input) => input.value);
    if (!selected.length) throw new Error("Bitte mindestens einen Unit-Test auswählen.");
    await start(selected);
  });
  onAction("#unit-start-all", () =>
    start([...element("#unit-test-catalog").querySelectorAll<HTMLInputElement>("input")].map((input) => input.value)),
  );
  return refresh;
}
