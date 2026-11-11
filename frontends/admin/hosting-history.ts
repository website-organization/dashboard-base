import type { HostingServerRecord } from "./generated/models/HostingServerRecord";
import { cell } from "../shared/elements";
import { hostingBytes, hostingDate, hostingPercent, hostingRate } from "./hosting-format";

export function hostingHistory(record: HostingServerRecord): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.hostingId = record.id;
  const title = document.createElement("summary");
  title.textContent = `Messverlauf · ${record.history.length} Stichproben im letzten Viertelstundenfenster`;
  details.append(title);
  if (!record.history.length) {
    const empty = document.createElement("p");
    empty.textContent = "Eine neue Messreihe wird erst nach erfolgreicher Serveranbindung aufgebaut.";
    details.append(empty);
    return details;
  }
  const scroll = document.createElement("div");
  scroll.className = "table-scroll";
  const table = document.createElement("table");
  table.innerHTML = `<caption>Reale Einzelmessungen; ein kurzer Ausschlag ist keine dauerhafte Kapazitätsprognose.</caption>
<thead><tr><th scope="col">Zeit</th><th scope="col">CPU</th><th scope="col">RAM verfügbar</th>
<th scope="col">Speicher frei</th><th scope="col">Empfang / Versand</th></tr></thead><tbody></tbody>`;
  const body = table.tBodies[0];
  for (const point of [...record.history].reverse()) {
    const row = body.insertRow();
    cell(row, hostingDate(point.observed_at));
    cell(row, hostingPercent(point.cpu_ratio));
    cell(row, hostingBytes(point.ram_available_bytes));
    cell(row, hostingBytes(point.free_bytes));
    cell(
      row,
      `${hostingRate(point.rx_bytes_per_second == null ? null : point.rx_bytes_per_second * 8)} / ` +
        hostingRate(point.tx_bytes_per_second == null ? null : point.tx_bytes_per_second * 8),
    );
    const labels = ["Zeit", "CPU", "RAM verfügbar", "Speicher frei", "Empfang / Versand"];
    Array.from(row.cells).forEach((column, index) => (column.dataset.label = labels[index]));
  }
  scroll.append(table);
  details.append(scroll);
  return details;
}
