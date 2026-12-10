import type { TargetRecord } from "./generated/models/TargetRecord";
import { element } from "../shared/elements";

export function leadMetrics(records: TargetRecord[]): void {
  const paid = records.filter((lead) => lead.paid).length;
  const values = [
    ["Zugewiesen", records.length],
    ["Offen", records.filter((lead) => ["NOT_CALLED", "DEFERRED"].includes(lead.telephone_status)).length],
    ["Bearbeitet", records.filter((lead) => !["NOT_CALLED", "DEFERRED"].includes(lead.telephone_status)).length],
    ["Zahlende Neukunden", paid],
    ["Provision", `${paid * 50} €`],
  ];
  const metrics = element("#metrics");
  metrics.replaceChildren();
  for (const [label, value] of values) {
    const metric = document.createElement("div");
    metric.className = "metric";
    const strong = document.createElement("strong");
    strong.textContent = String(value);
    metric.append(strong, String(label));
    metrics.append(metric);
  }
}
