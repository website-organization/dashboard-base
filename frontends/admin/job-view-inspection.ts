import type { jobTimingDisplay } from "./job-timing-display";
import type { TimedWindow } from "./job-timing-values";
import { planningDetails, planningText, whenPlanningOpens } from "./job-website-mapping";
import "./job-inspection-details.css";

type Data = Record<string, unknown>;
type Clock = ReturnType<typeof jobTimingDisplay>;

function object(value: unknown): Data {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Data) : {};
}
function entries(value: unknown): Data[] {
  return Array.isArray(value) ? value.map(object) : [];
}
function windowOf(item: Data): TimedWindow {
  return {
    started_at: typeof item.started_at === "string" ? item.started_at : null,
    finished_at: typeof item.finished_at === "string" ? item.finished_at : null,
  };
}
function viewWindow(view: Data): TimedWindow {
  const browser = object(view.browser);
  const end = windowOf(browser.error ? browser : object(view.luna));
  return { started_at: windowOf(browser).started_at, finished_at: end.finished_at };
}
function groupWindow(views: Data[]): TimedWindow {
  const windows = views.map(viewWindow);
  const starts = windows.flatMap((item) => (item.started_at ? [Date.parse(item.started_at)] : []));
  const ends = windows.flatMap((item) => (item.finished_at ? [Date.parse(item.finished_at)] : []));
  return {
    started_at: starts.length ? new Date(Math.min(...starts)).toISOString() : null,
    finished_at: ends.length && ends.length === windows.length ? new Date(Math.max(...ends)).toISOString() : null,
  };
}
function group(label: string, key: string, time: TimedWindow, clock: Clock) {
  const panel = planningDetails(label, key);
  const duration = document.createElement("span");
  clock.duration(duration, time);
  panel.querySelector("summary")?.append(duration);
  return panel;
}
function browserContents(panel: HTMLElement, browser: Data) {
  for (const event of entries(browser.events)) {
    const figure = document.createElement("figure");
    const caption = document.createElement("figcaption");
    caption.textContent = `${String(event.message)} · ${Number(event.top)} / ${Number(event.height)} px`;
    figure.append(caption);
    const url = object(event.image).url;
    if (typeof url === "string" && /^\/api\/jobs\/website-builds\/\d+\/inspection\/\d+\/[a-f0-9]{32}-(390|1440)-\d{6}\.jpg$/.test(url)) {
      const image = document.createElement("img");
      image.alt = caption.textContent;
      image.loading = "lazy";
      image.style.maxWidth = "100%";
      image.src = url;
      figure.append(image);
    }
    panel.append(figure);
  }
  for (const entry of entries(browser.diagnostics)) panel.append(planningText(`${String(entry.message)} · ${String(entry.url)}`));
  if (browser.stop === "time_limit")
    panel.append(planningText("Nach drei Minuten beendet. Die bis dahin erfassten Beobachtungen wurden gespeichert."));
  if (typeof browser.error === "string") panel.append(planningText(browser.error));
}

function modelText(raw: string): HTMLElement {
  const text = document.createElement("pre");
  try {
    text.textContent = JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    text.textContent = raw;
  }
  return text;
}

function selectionPanel(report: Data, pages: Data[], key: string, clock: Clock) {
  const selection = object(report.selection);
  const groupKey = key + "-selection";
  const panel = group("1. Wahl der Stichprobe", groupKey, windowOf(selection), clock);
  const input = planningDetails("Eingabe", groupKey + "-input");
  const output = planningDetails("Ausgabe", groupKey + "-output");
  if (selection.reconstructed === true)
    panel.append(planningText("Aus gespeicherten Auftragsdaten rekonstruiert. Die Dauer reicht bis zur Beauftragung der ersten Browseransicht."));
  whenPlanningOpens(input, () => {
    if (typeof selection.request === "string") {
      if (typeof selection.model === "string") input.append(planningText(`${selection.model} · Denkaufwand ${String(selection.reasoning_effort)}`));
      input.append(modelText(selection.request));
      if (selection.schema) input.append(planningText("Antwortschema"), modelText(JSON.stringify(selection.schema)));
    } else {
      input.append(
        planningText(selection.started_at && !selection.finished_at ? "Modellaufruf wird vorbereitet." : "Modelleingabe nicht protokolliert."),
      );
    }
  });
  whenPlanningOpens(output, () => {
    if (typeof selection.output === "string") output.append(modelText(selection.output));
    if (typeof selection.error === "string") output.append(planningText(selection.error));
    if (pages.length) {
      const list = document.createElement("ul");
      for (const page of pages) {
        const item = document.createElement("li");
        item.textContent = `${String(page.title)} · ${String(page.path)}`;
        list.append(item);
      }
      output.append(planningText("Ausgewählte Seiten"), list);
    } else if (!selection.output && !selection.error)
      output.append(planningText(report.finished_at ? "Keine Seitenauswahl überliefert." : "Seitenauswahl steht aus."));
  });
  panel.append(input, output);
  return panel;
}

export function jobViewInspection(report: Data, status: string, key: string, clock: Clock) {
  const state = typeof report.verdict === "string" ? report.verdict : report.finished_at || status === "BLOCKED" ? "Prüfung unvollständig" : "Läuft";
  const root = group(`${state} · Prüfung der Umsetzung`, key, windowOf(report), clock);
  root.classList.add("job-view-inspection");
  if (typeof report.error === "string") root.append(planningText(report.error));
  const pages = entries(report.pages);
  const checked = groupWindow(pages.flatMap((page) => entries(page.views)));
  if (typeof report.checking_started_at === "string") checked.started_at = report.checking_started_at;
  if (checked.started_at) checked.finished_at = windowOf(report).finished_at;
  const checks = group("2. Prüfung", key + "-checks", checked, clock);
  root.append(selectionPanel(report, pages, key, clock), checks);
  for (const page of pages) {
    const views = entries(page.views);
    const pageKey = key + "-" + String(page.id);
    const section = group(String(page.title), pageKey, groupWindow(views), clock);
    for (const view of views) {
      const viewKey = pageKey + "-" + String(view.width);
      const browser = object(view.browser),
        luna = object(view.luna);
      const device = group(view.width === 390 ? "Mobil" : "Desktop", viewKey, viewWindow(view), clock);
      const playwright = group("Playwright", viewKey + "-browser", windowOf(browser), clock);
      whenPlanningOpens(playwright, () => browserContents(playwright, browser));
      const analysis = group("Luna-Auswertung", viewKey + "-luna", windowOf(luna), clock);
      if (typeof luna.error === "string") analysis.append(planningText(luna.error));
      else if (typeof luna.text === "string" && luna.text) analysis.append(planningText(luna.text));
      device.append(playwright, analysis);
      section.append(device);
    }
    checks.append(section);
  }
  return root;
}
