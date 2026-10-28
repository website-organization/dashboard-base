import type { TargetRecord } from "./generated/models/TargetRecord";
import { element } from "../shared/elements";

function chart(value: number, total: number, title: string): HTMLElement {
  const wrapper = document.createElement("div");
  wrapper.className = "statistics-content";
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  svg.setAttribute("viewBox", "0 0 240 240");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${title}: ${value} von ${total} zugewiesenen Leads`);
  const percent = total ? Math.round((value / total) * 100) : 0;
  for (const foreground of [false, true]) {
    const circle = document.createElementNS(namespace, "circle");
    for (const [name, content] of Object.entries({ cx: "120", cy: "120", r: "92", fill: "none", "stroke-width": "22" })) {
      circle.setAttribute(name, content);
    }
    circle.setAttribute("stroke", foreground ? "#255c46" : "#e3e9e4");
    if (foreground) {
      circle.setAttribute("pathLength", "100");
      circle.setAttribute("stroke-dasharray", `${total ? (value / total) * 100 : 0} 100`);
      circle.setAttribute("transform", "rotate(-90 120 120)");
    }
    svg.append(circle);
  }
  for (const [text, y, size] of [
    [String(value), "124", "48"],
    [`${percent} %`, "155", "18"],
  ]) {
    const label = document.createElementNS(namespace, "text");
    label.setAttribute("x", "120");
    label.setAttribute("y", y);
    label.setAttribute("text-anchor", "middle");
    label.setAttribute("font-size", size);
    label.setAttribute("fill", "#203044");
    label.textContent = text;
    svg.append(label);
  }
  const description = document.createElement("div");
  const heading = document.createElement("h3");
  heading.textContent = title;
  const summary = document.createElement("p");
  summary.textContent = total ? `${value} von ${total} zugewiesenen Leads · ${percent} %` : "Noch keine zugewiesenen Leads vorhanden.";
  const legend = document.createElement("p");
  legend.className = "statistics-legend";
  legend.textContent = `Grün: ${title} · Hell: übrige zugewiesene Leads`;
  description.append(heading, summary, legend);
  wrapper.append(svg, description);
  return wrapper;
}

export function leadStatistics(): (records: TargetRecord[]) => void {
  const dialog = element<HTMLDialogElement>("#statistics-dialog");
  let records: TargetRecord[] = [];
  let index = 0;
  function draw(): void {
    const values = [
      ["Bearbeitete Leads", records.filter((lead) => lead.telephone_status !== "NOT_CALLED").length],
      ["E-Mail zugesagt", records.filter((lead) => lead.email_approved).length],
      ["Zahlende Neukunden", records.filter((lead) => lead.paid).length],
    ] as const;
    const [title, value] = values[index];
    element("#statistics-chart").replaceChildren(chart(value, records.length, title));
    element("#statistics-page").textContent = `${index + 1} von ${values.length}`;
    element<HTMLButtonElement>("#statistics-previous").disabled = index === 0;
    element<HTMLButtonElement>("#statistics-next").disabled = index === values.length - 1;
  }
  function navigate(direction: number): void {
    index = Math.min(2, Math.max(0, index + direction));
    draw();
  }
  element("#processed-leads").addEventListener("click", () => {
    draw();
    if (!dialog.open) dialog.showModal();
  });
  element("#close-statistics").addEventListener("click", () => dialog.close());
  element("#statistics-previous").addEventListener("click", () => navigate(-1));
  element("#statistics-next").addEventListener("click", () => navigate(1));
  dialog.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    navigate(event.key === "ArrowLeft" ? -1 : 1);
  });
  return (current) => {
    records = current;
    draw();
  };
}
