import { liveEvents } from "./live-events";
import { retainLiveFocus } from "./live-focus";

type LiveView = {
  element: HTMLElement;
  tables: string[];
  refresh: () => Promise<void>;
  preserveFocus?: boolean;
  failed?: (error: unknown) => void;
};

export function liveView(view: LiveView): () => void {
  let dirty = false;
  let running = false;
  let stopped = false;
  let timer = 0;
  function visible(): boolean {
    return (
      view.element.isConnected &&
      !document.hidden &&
      !view.element.closest("[hidden]") &&
      (!(view.element instanceof HTMLDialogElement) || view.element.open)
    );
  }
  async function refresh(): Promise<void> {
    if (stopped || running || !dirty || !visible()) return;
    running = true;
    dirty = false;
    const restoreFocus = view.preserveFocus === false ? () => undefined : retainLiveFocus(view.element);
    try {
      await view.refresh();
    } catch (error) {
      dirty = true;
      if (error instanceof Error && "status" in error && (error.status === 401 || error.status === 403)) location.reload();
      else view.failed?.(error);
    } finally {
      restoreFocus();
      running = false;
      if (dirty && visible() && !stopped) timer = window.setTimeout(() => void refresh(), 1000);
    }
  }
  function schedule(): void {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => void refresh(), 25);
  }
  const unsubscribe = liveEvents((tables) => {
    if (!tables.includes("*") && !tables.some((table) => view.tables.includes(table))) return;
    dirty = true;
    schedule();
  });
  const observer = new MutationObserver(() => {
    if (dirty) schedule();
  });
  observer.observe(document.body, { subtree: true, attributes: true, attributeFilter: ["hidden", "open"] });
  const activate = (): void => {
    if (dirty) schedule();
  };
  document.addEventListener("visibilitychange", activate);
  window.addEventListener("focus", activate);
  function stop(): void {
    if (stopped) return;
    stopped = true;
    window.clearTimeout(timer);
    unsubscribe();
    observer.disconnect();
    document.removeEventListener("visibilitychange", activate);
    window.removeEventListener("focus", activate);
  }
  if (view.element instanceof HTMLDialogElement) view.element.addEventListener("close", stop, { once: true });
  return stop;
}

const rendered = new WeakMap<HTMLElement, string>();

export function unchanged(element: HTMLElement, value: unknown): boolean {
  const signature = JSON.stringify(value);
  if (rendered.get(element) === signature) return true;
  rendered.set(element, signature);
  return false;
}
