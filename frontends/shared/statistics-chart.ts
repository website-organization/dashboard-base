export function statisticsChart(value: number, total: number, title: string): HTMLElement {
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
