import { jobDate } from "./job-format";

export function planningTiming(start: string | null, end: string | null, running: boolean): HTMLElement {
  const text = document.createElement("p");
  function update(): void {
    let duration = "Nicht überliefert";
    if (start && (end || running)) {
      const difference = (end ? Date.parse(end) : Date.now()) - Date.parse(start);
      if (Number.isFinite(difference)) {
        const seconds = Math.max(0, Math.floor(difference / 1000));
        duration = `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min ${seconds % 60} s`;
      }
    }
    text.textContent = `Dauer: ${duration} · Start: ${jobDate(start)} · Ende: ${end ? jobDate(end) : running ? "Läuft" : "Nicht überliefert"}`;
  }
  update();
  if (running && start && !end) {
    const timer = window.setInterval(() => {
      if (!text.isConnected) window.clearInterval(timer);
      else update();
    }, 1000);
  }
  return text;
}
