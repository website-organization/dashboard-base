import type { HostingServerRecord } from "./generated/models/HostingServerRecord";
import { hostingBytes, hostingDate, hostingPercent, hostingRate, hostingState } from "./hosting-format";
import { hostingHistory } from "./hosting-history";
import { objectFields } from "./object-fields";

export function hostingCard(record: HostingServerRecord, edit: (value: HostingServerRecord) => void): HTMLElement {
  const card = document.createElement("article");
  card.className = "hosting-card";
  const capacity = record.capacity;
  const assessment = capacity?.assessment;
  const resources = assessment?.resources;
  const heading = document.createElement("h3");
  heading.textContent = `${record.id} · ${record.ipv4}`;
  const status = document.createElement("p");
  status.className = `hosting-state hosting-state-${assessment?.state ?? "UNKNOWN"}`;
  status.textContent = `${hostingState(assessment?.state ?? "UNKNOWN")} · ${record.active ? "Aufnahme freigegeben" : "Für neue Websites gesperrt"}`;
  card.append(heading, status);
  const reasons = document.createElement("ul");
  for (const reason of assessment?.reasons ?? ["Aktuelle vollständige Messwerte fehlen; keine weitere Website wird ungeprüft zugeteilt."]) {
    const entry = document.createElement("li");
    entry.textContent = reason;
    reasons.append(entry);
  }
  card.append(
    reasons,
    objectFields([
      ["Bestand", `${record.live_websites} Livewebsites · ${record.assigned_customers} zugeordnete Kunden`],
      ["Messzeitpunkt", hostingDate(record.measured_at)],
      ["Messbasis", assessment ? `${assessment.samples} Stichproben · ${(assessment.covered_seconds / 60).toFixed(1)} Minuten` : "nicht ausreichend"],
      ["Datenträger belegt / gesamt", `${hostingBytes(record.measurement?.used_bytes)} / ${hostingBytes(record.measurement?.total_bytes)}`],
      ["Tatsächlich frei", hostingBytes(record.measurement?.free_bytes)],
      ["Betriebspuffer", hostingBytes(capacity?.operating_headroom_bytes)],
      ["Reservierte Veröffentlichungen", capacity ? `${capacity.reserved_publications} · ${hostingBytes(capacity.reserved_bytes)}` : "unbekannt"],
      ["Nutzbare Speicherreserve", hostingBytes(capacity?.available_bytes)],
      [
        "Speichertrend",
        capacity?.disk_growth_bytes_per_day == null
          ? "Noch keine vollständige Tageshistorie"
          : `${hostingBytes(capacity.disk_growth_bytes_per_day)} pro Tag · vergangener Verlauf, kein genaues Kaufdatum`,
      ],
      [
        "CPU Mittel / P95 / Spitze",
        `${hostingPercent(resources?.cpu_average)} / ${hostingPercent(resources?.cpu_p95)} / ${hostingPercent(resources?.cpu_peak)}`,
      ],
      ["RAM verfügbar P05 / Minimum", `${hostingBytes(resources?.ram_available_p05_bytes)} / ${hostingBytes(resources?.ram_available_min_bytes)}`],
      ["RAM Betriebspuffer / reserviert", `${hostingBytes(resources?.ram_operating_bytes)} / ${hostingBytes(resources?.ram_reserved_bytes)}`],
      ["Netzwerk P95 / Spitze", `${hostingRate(resources?.network_p95_bps)} / ${hostingRate(resources?.network_peak_bps)}`],
      ["Anbindungsobergrenze", hostingRate(resources?.bandwidth_ceiling_bps ?? record.bandwidth_ceiling_bps)],
      ["Quelle", resources?.bandwidth_source ?? record.bandwidth_source ?? "noch nicht belegt"],
      [
        "Höchster 5-Minuten-P95 der Antwortzeiten",
        !resources
          ? "unbekannt"
          : resources.response_p95_peak_seconds == null
            ? "Keine Anfragen im Messfenster"
            : `${resources.response_p95_peak_seconds.toFixed(3)} s`,
      ],
      [
        "HTTP-Fehleranteil / Netzwerkfehler",
        resources ? `${hostingPercent(resources.http_error_ratio_peak)} / ${resources.network_faults}` : "unbekannt",
      ],
    ]),
  );
  const uncertainty = document.createElement("p");
  uncertainty.className = "hint";
  uncertainty.textContent = "Die Anbindungsobergrenze garantiert keinen freien Durchsatz. Website-Anzahlen sind keine Kapazitätslimits.";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.textContent = `${record.id} bearbeiten`;
  button.addEventListener("click", () => edit(record));
  card.append(uncertainty, hostingHistory(record), button);
  return card;
}
