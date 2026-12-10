import type { JobPhasePage } from "./generated/models/JobPhasePage";

type WorkPage = {
  page: JobPhasePage;
  status: string;
  label: string;
  loadPage?: (key: string) => Promise<JobPhasePage>;
  update: (next: WorkPage) => void;
};
const pages = new WeakMap<HTMLElement, WorkPage>();

export function registerWorkPage(element: HTMLElement, page: WorkPage): void {
  pages.set(element, page);
}

export function retainWorkPages(content: HTMLElement, result: HTMLElement): void {
  const previous = new Map(
    Array.from(content.querySelectorAll<HTMLElement>(".job-work-page[data-panel-key]"), (item) => [item.dataset.panelKey, item]),
  );
  for (const candidate of result.querySelectorAll<HTMLElement>(".job-work-page[data-panel-key]")) {
    const retained = previous.get(candidate.dataset.panelKey);
    const current = retained && pages.get(retained);
    const next = pages.get(candidate);
    if (!retained || retained === candidate || !current || !next) continue;
    current.update(next);
    candidate.replaceWith(retained);
  }
}
