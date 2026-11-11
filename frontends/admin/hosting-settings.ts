import type { HostingApi } from "./generated/apis/HostingApi";
import type { HostingServerRecord } from "./generated/models/HostingServerRecord";
import type { HostingServerList } from "./generated/models/HostingServerList";
import { element, onAction, showError } from "../shared/elements";
import { hostingCard } from "./hosting-card";
import { hostingBytes, hostingDate } from "./hosting-format";

export function hostingSettings(client: HostingApi): () => Promise<void> {
  let selected: HostingServerRecord | null = null;
  const form = element<HTMLFormElement>("#hosting-settings");
  function edit(record: HostingServerRecord | null): void {
    selected = record;
    element("#hosting-editor-title").textContent = record ? `${record.id} bearbeiten` : "Server hinzufügen";
    const address = element<HTMLInputElement>("#hosting-ipv4");
    address.value = record?.ipv4 ?? "";
    address.readOnly = !!record && record.assigned_customers > 0;
    element<HTMLInputElement>("#hosting-bandwidth").value = record?.bandwidth_ceiling_bps ? String(record.bandwidth_ceiling_bps / 1000000) : "";
    element<HTMLInputElement>("#hosting-source").value = record?.bandwidth_source ?? "";
    const active = element<HTMLInputElement>("#hosting-active");
    active.checked = record?.active ?? false;
    active.disabled = !record;
    form.hidden = false;
    form.scrollIntoView({ block: "nearest" });
  }
  function show(data: HostingServerList): void {
    const list = element("#hosting-servers");
    const opened = new Set(Array.from(list.querySelectorAll<HTMLDetailsElement>("details[open]")).map((entry) => entry.dataset.hostingId));
    list.replaceChildren(...data.items.map((record) => hostingCard(record, edit)));
    for (const details of list.querySelectorAll<HTMLDetailsElement>("details")) details.open = opened.has(details.dataset.hostingId);
    element("#hosting-overview").textContent = data.overview.message;
    element("#hosting-overview").className = `hosting-state hosting-state-${data.overview.state}`;
    element("#hosting-count").textContent =
      `${data.overview.production_servers} Kundenhostingserver · ${data.overview.accepting_servers} mit Aufnahmereserve`;
    const policy = data.overview.policy;
    element("#hosting-policy").textContent =
      `Bewertung über ${policy.window_minutes} Minuten, mindestens ${policy.minimum_coverage_seconds / 60} Minuten zusammenhängend; ` +
      `Messlücken höchstens ${policy.maximum_gap_seconds} Sekunden, aktuelle Messung höchstens ${policy.freshness_seconds} Sekunden alt. ` +
      `CPU-Warnung ab ${policy.cpu_warning * 100} %, Aufnahmestopp ab ${policy.cpu_stop * 100} % einschließlich Reservierungen. ` +
      `Netzwerk-Warnung ab ${policy.network_warning * 100} % der belegten Obergrenze; ` +
      `Erholung erst unter ${policy.cpu_recovery * 100} % CPU und ${policy.network_recovery * 100} % Netzbelastung mit freien Betriebspuffern.`;
    const preview = data.preview;
    element("#hosting-preview").textContent = preview
      ? `${preview.id} · ${preview.ipv4} · Messung ${hostingDate(preview.measured_at)}` +
        ` · Datenträger frei ${hostingBytes(preview.measurement?.free_bytes)}`
      : "Vorschauen bleiben auf dem Dashboard-Server. Separate Messwerte sind derzeit nicht angebunden.";
  }
  async function refresh(): Promise<void> {
    show(await client.listHostingServers());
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
    show(await client.refreshHostingMeasurements());
    element("#hosting-result").textContent = "Neueste verfügbare Servermessungen übernommen.";
  });
  onAction("#hosting-settings", async () => {
    const bandwidth = element<HTMLInputElement>("#hosting-bandwidth").value;
    const source = element<HTMLInputElement>("#hosting-source").value.trim();
    const value = {
      ipv4: element<HTMLInputElement>("#hosting-ipv4").value.trim(),
      active: element<HTMLInputElement>("#hosting-active").checked,
      bandwidth_ceiling_bps: bandwidth ? Number(bandwidth) * 1000000 : null,
      bandwidth_source: source || null,
    };
    if (value.bandwidth_ceiling_bps !== null && !Number.isSafeInteger(value.bandwidth_ceiling_bps))
      throw new Error("Gültige Anbindungsobergrenze erforderlich.");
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
  window.setInterval(() => {
    if (!document.hidden && !element("#panel-hosting").hidden) void refresh().catch(showError);
  }, 30000);
  return refresh;
}
