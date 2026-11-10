import type { FreelancerProgress } from "../admin/generated/models/FreelancerProgress";
import { statisticsPeriod, type StatisticsRange } from "./statistics-period";
import { statisticsChart } from "./statistics-chart";

export function statisticsPanel(load: (range: StatisticsRange) => Promise<FreelancerProgress>): {
  element: HTMLElement;
  refresh: () => Promise<void>;
} {
  const body = document.createElement("div");
  const summary = document.createElement("p");
  summary.setAttribute("aria-live", "polite");
  const chart = document.createElement("div");
  chart.className = "statistics-chart";
  const controls = document.createElement("div");
  controls.className = "actions statistics-navigation";
  const previous = document.createElement("button");
  const next = document.createElement("button");
  const page = document.createElement("span");
  page.setAttribute("aria-live", "polite");
  previous.type = next.type = "button";
  previous.className = next.className = "secondary";
  previous.textContent = "Zurück";
  previous.setAttribute("aria-label", "Vorheriges Diagramm");
  next.textContent = "Weiter";
  next.setAttribute("aria-label", "Nächstes Diagramm");
  controls.append(previous, page, next);
  let range: StatisticsRange = {};
  let index = 0;
  let revision = 0;
  let record: FreelancerProgress | null = null;
  function draw(): void {
    controls.hidden = !record;
    if (!record) return;
    const values = [
      ["Bearbeitete Leads", record.processed],
      ["E-Mail zugesagt", record.approved],
      ["Zahlende Neukunden", record.paid],
    ] as const;
    const [title, count] = values[index];
    chart.replaceChildren(statisticsChart(count, record.assigned, title));
    page.textContent = `${index + 1} von ${values.length}`;
    previous.disabled = index === 0;
    next.disabled = index === values.length - 1;
    summary.textContent = `${record.assigned} zugewiesen · ${record.contacted} erreicht · ${record.commission_eur} € Provision`;
  }
  async function refresh(): Promise<void> {
    const requested = ++revision;
    record = null;
    chart.replaceChildren();
    summary.textContent = "Statistik wird geladen …";
    draw();
    try {
      const result = await load(range);
      if (requested !== revision) return;
      record = result;
      draw();
    } catch (error) {
      if (requested === revision) summary.textContent = "Statistik konnte nicht geladen werden. Bitte erneut versuchen.";
      throw error;
    }
  }
  const period = statisticsPeriod(async (current) => {
    range = current;
    await refresh();
  });
  const description = document.createElement("p");
  description.textContent = "Aktueller Bearbeitungs- und Zahlungsstand der im gewählten Zeitraum zugewiesenen Leads. Datumsgrenzen: Europe/Berlin.";
  body.append(period, description, summary, chart, controls);
  previous.addEventListener("click", () => {
    index = Math.max(0, index - 1);
    draw();
  });
  next.addEventListener("click", () => {
    index = Math.min(2, index + 1);
    draw();
  });
  body.addEventListener("keydown", (event) => {
    if (!(event.target instanceof HTMLButtonElement) || !controls.contains(event.target)) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    index = Math.min(2, Math.max(0, index + (event.key === "ArrowRight" ? 1 : -1)));
    draw();
  });
  return { element: body, refresh };
}
