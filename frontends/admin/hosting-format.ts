export function hostingBytes(value: number | null | undefined): string {
  return value == null ? "unbekannt" : `${(value / 1024 ** 3).toLocaleString("de-DE", { maximumFractionDigits: 2 })} GiB`;
}

export function hostingPercent(value: number | null | undefined): string {
  return value == null ? "unbekannt" : value.toLocaleString("de-DE", { style: "percent", maximumFractionDigits: 1 });
}

export function hostingRate(value: number | null | undefined): string {
  return value == null ? "unbekannt" : `${(value / 1000000).toLocaleString("de-DE", { maximumFractionDigits: 2 })} Mbit/s`;
}

export function hostingDate(value: string | null): string {
  return value ? new Date(value).toLocaleString("de-DE") : "noch nie gemessen";
}

export function hostingState(value: string): string {
  const labels: Record<string, string> = {
    AVAILABLE: "Gemessene Reserven ausreichend",
    PREPARE: "Weiteren Server vorbereiten",
    EXHAUSTED: "Ressourcen knapp",
    UNKNOWN: "Nicht zuverlässig bewertbar",
    FAULT: "Technische Störung",
    BUSY: "Vorübergehende Lastspitze",
    CLOSED: "Aufnahmefreigabe prüfen",
  };
  return labels[value] ?? "Nicht zuverlässig bewertbar";
}
