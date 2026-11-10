import { element } from "../shared/elements";

let timer: number | undefined;

export function importConfirmation(count: number): void {
  if (timer !== undefined) window.clearTimeout(timer);
  const notice = element("#import-result");
  notice.textContent = `${count} ${count === 1 ? "Lead" : "Leads"} importiert.`;
  notice.hidden = false;
  timer = window.setTimeout(() => {
    notice.hidden = true;
    notice.textContent = "";
    timer = undefined;
  }, 4000);
}
