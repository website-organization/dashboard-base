export type StatisticsRange = { from?: string; to?: string };

function iso(date: Date): string {
  if (!Number.isFinite(date.getTime()) || date.getUTCFullYear() < 1 || date.getUTCFullYear() > 9999) throw new Error("Ungültiges Datum.");
  return date.toISOString().slice(0, 10);
}

function calendarDate(value: string): Date {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) throw new Error("Bitte ein gültiges Datum auswählen.");
  const date = new Date(`${value}T00:00:00Z`);
  if (iso(date) !== value) throw new Error("Bitte ein gültiges Datum auswählen.");
  return date;
}

function shifted(date: Date, days: number): Date {
  return new Date(date.getTime() + days * 86400000);
}

export function statisticsRange(mode: string, selected: string, from: string, to: string, today: string): StatisticsRange {
  if (mode === "ALL") return {};
  if (mode === "CUSTOM") {
    if (!from || !to || from > to) throw new Error("Bitte einen gültigen Zeitraum auswählen.");
    calendarDate(from);
    calendarDate(to);
    return { from, to };
  }
  if (!["THIS_MONTH", "LAST_MONTH", "MONTH", "THIS_WEEK", "LAST_WEEK", "WEEK"].includes(mode)) throw new Error("Ungültiger Zeitraum.");
  if (["THIS_MONTH", "LAST_MONTH", "MONTH"].includes(mode)) {
    if (mode === "MONTH" && !/^\d{4}-(0[1-9]|1[0-2])$/.test(selected)) throw new Error("Bitte einen Monat auswählen.");
    const first = calendarDate(`${mode === "MONTH" ? selected : iso(calendarDate(today)).slice(0, 7)}-01`);
    if (mode === "LAST_MONTH") first.setUTCMonth(first.getUTCMonth() - 1);
    const next = new Date(first);
    next.setUTCMonth(next.getUTCMonth() + 1);
    return { from: iso(first), to: iso(shifted(next, -1)) };
  }
  let monday: Date;
  if (mode === "WEEK") {
    const match = /^(\d{4})-W(0[1-9]|[1-4]\d|5[0-3])$/.exec(selected);
    if (!match) throw new Error("Bitte eine Kalenderwoche auswählen.");
    const fourth = calendarDate(`${match[1]}-01-04`);
    monday = shifted(fourth, -((fourth.getUTCDay() + 6) % 7) + (Number(match[2]) - 1) * 7);
    if (shifted(monday, 3).getUTCFullYear() !== Number(match[1])) throw new Error("Diese Kalenderwoche existiert nicht.");
  } else {
    const current = calendarDate(today);
    monday = shifted(current, -((current.getUTCDay() + 6) % 7));
    if (mode === "LAST_WEEK") monday = shifted(monday, -7);
  }
  return { from: iso(monday), to: iso(shifted(monday, 6)) };
}

export function statisticsPeriod(changed: (range: StatisticsRange) => Promise<void>): HTMLFormElement {
  const form = document.createElement("form");
  form.className = "statistics-period";
  form.innerHTML = `<label>Zeitraum der Zuweisung<select name="period">
    <option value="ALL">Gesamter Zeitraum</option><option value="THIS_MONTH">Dieser Monat</option>
    <option value="LAST_MONTH">Letzter Monat</option><option value="MONTH">Bestimmter Monat</option>
    <option value="THIS_WEEK">Diese Woche</option><option value="LAST_WEEK">Letzte Woche</option>
    <option value="WEEK">Bestimmte Kalenderwoche</option><option value="CUSTOM">Eigener Zeitraum</option></select></label>
    <label hidden>Monat<input name="month" type="month" /></label><label hidden>Kalenderwoche<input name="week" type="week" /></label>
    <label hidden>Von<input name="from" type="date" /></label><label hidden>Bis einschließlich<input name="to" type="date" /></label>
    <button type="submit">Zeitraum anzeigen</button>`;
  const control = (name: string): HTMLInputElement => form.elements.namedItem(name) as HTMLInputElement;
  const mode = form.elements.namedItem("period") as HTMLSelectElement;
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  control("month").value = today.slice(0, 7);
  control("from").value = today;
  control("to").value = today;
  mode.addEventListener("change", () => {
    for (const [name, visible] of [
      ["month", mode.value === "MONTH"],
      ["week", mode.value === "WEEK"],
      ["from", mode.value === "CUSTOM"],
      ["to", mode.value === "CUSTOM"],
    ] as const) {
      const input = control(name);
      input.closest("label")!.hidden = !visible;
      input.required = visible;
    }
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const selected = control(mode.value === "WEEK" ? "week" : "month").value;
    const notice = form.querySelector<HTMLElement>("[role=status]") ?? document.createElement("p");
    notice.setAttribute("role", "status");
    notice.textContent = "";
    form.append(notice);
    void Promise.resolve()
      .then(() => changed(statisticsRange(mode.value, selected, control("from").value, control("to").value, today)))
      .catch((error: unknown) => {
        notice.textContent = error instanceof Error ? error.message : "Statistik konnte nicht geladen werden.";
      });
  });
  return form;
}
