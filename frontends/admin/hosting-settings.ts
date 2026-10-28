import type { HostingApi } from "./generated/apis/HostingApi";
import type { HostingServerRecord } from "./generated/models/HostingServerRecord";
import { cell, element, onAction, showError } from "../shared/elements";

const gibibyte = 1024 ** 3;
const states = { READY: "Erreichbar", UNREACHABLE: "Keine aktuellen Messwerte", STALE: "Messwerte veraltet", DISABLED: "Deaktiviert" };

function bytes(value: number): string {
  return `${(value / gibibyte).toLocaleString("de-DE", { maximumFractionDigits: 2 })} GiB`;
}

function rate(value: number | null): string {
  return value === null ? "wird bestimmt" : `${(value / 1024).toLocaleString("de-DE", { maximumFractionDigits: 1 })} KiB/s`;
}

export function hostingSettings(client: HostingApi): () => Promise<void> {
  let selected: HostingServerRecord | null = null;
  const form = element<HTMLFormElement>("#hosting-settings");
  function edit(record: HostingServerRecord | null): void {
    selected = record;
    element("#hosting-editor-title").textContent = record ? `${record.id} bearbeiten` : "Server hinzufügen";
    const address = element<HTMLInputElement>("#hosting-ipv4");
    address.value = record?.ipv4 ?? "";
    address.readOnly = !!record && (record.role === "PREVIEW" || record.assigned_customers > 0);
    element<HTMLInputElement>("#hosting-disk").value = record?.disk_limit_bytes ? String(record.disk_limit_bytes / gibibyte) : "";
    element<HTMLInputElement>("#hosting-sites").value = String(record?.site_limit ?? 100);
    element<HTMLInputElement>("#hosting-active").checked = record?.active ?? true;
    form.hidden = false;
    form.scrollIntoView({ block: "nearest" });
  }
  function show(records: HostingServerRecord[]): void {
    const table = element<HTMLTableSectionElement>("#hosting-servers");
    table.replaceChildren();
    for (const record of records) {
      const row = table.insertRow();
      row.id = `hosting-${record.id}`;
      cell(row, `${record.id} · ${record.role === "PREVIEW" ? "Vorschauen (Dashboard)" : "Kundenwebsites"}`);
      cell(row, record.ipv4);
      const measured = record.measured_at ? new Date(record.measured_at).toLocaleString("de-DE") : "noch nie gemessen";
      cell(row, `${states[record.state]} · ${measured}`);
      cell(row, record.disk_limit_bytes ? bytes(record.disk_limit_bytes) : "wird eingerichtet");
      const measurement = record.measurement;
      cell(row, measurement ? `${bytes(measurement.used_bytes)} / ${bytes(measurement.total_bytes)} / ${bytes(measurement.free_bytes)}` : "—");
      cell(row, `${measurement?.website_count ?? "—"} / ${record.site_limit}`);
      cell(row, record.capacity ? `${bytes(record.capacity.reserved_bytes)} · ${record.capacity.reserved_slots} Slots` : "—");
      cell(row, measurement ? `${rate(measurement.rx_bytes_per_second)} / ${rate(measurement.tx_bytes_per_second)}` : "—");
      const action = row.insertCell();
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = "Bearbeiten";
      button.setAttribute("aria-label", `${record.id} bearbeiten`);
      button.addEventListener("click", () => edit(record));
      action.append(button);
    }
  }
  async function refresh(): Promise<void> {
    show((await client.listHostingServers()).items);
  }
  onAction("#hosting-new", () => {
    edit(null);
    return Promise.resolve();
  });
  onAction("#hosting-cancel", () => {
    form.hidden = true;
    return Promise.resolve();
  });
  onAction("#hosting-refresh", async () => {
    show((await client.refreshHostingMeasurements()).items);
    element("#hosting-result").textContent = "Neueste verfügbare Servermessungen übernommen.";
  });
  onAction("#hosting-settings", async () => {
    const value = {
      ipv4: element<HTMLInputElement>("#hosting-ipv4").value.trim(),
      disk_limit_bytes: Math.round(Number(element<HTMLInputElement>("#hosting-disk").value) * gibibyte),
      site_limit: Number(element<HTMLInputElement>("#hosting-sites").value),
      active: element<HTMLInputElement>("#hosting-active").checked,
    };
    if (!Number.isSafeInteger(value.disk_limit_bytes)) throw new Error("Gültige Speichergrenze erforderlich.");
    try {
      const saved = selected
        ? await client.updateHostingServer({ serverId: selected.id, hostingServerUpdateRequest: { ...value, version: selected.version } })
        : await client.createHostingServer({ hostingServerRequest: value });
      form.hidden = true;
      element("#hosting-result").textContent = `${saved.id} gespeichert.`;
      await refresh();
    } catch (error) {
      await refresh().catch(showError);
      throw error;
    }
  });
  return refresh;
}
