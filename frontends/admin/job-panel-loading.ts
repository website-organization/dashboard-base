const loaders = new WeakMap<HTMLDetailsElement, () => Promise<void>>();

export function registerPanelLoader(panel: HTMLDetailsElement, load: () => Promise<void>): void {
  loaders.set(panel, load);
}

export async function loadPanel(panel: HTMLDetailsElement): Promise<void> {
  await loaders.get(panel)?.();
}
