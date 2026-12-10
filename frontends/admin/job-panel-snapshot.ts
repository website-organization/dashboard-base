const snapshots = new WeakMap<HTMLElement, Map<HTMLElement, () => void>>();

export function retainPanelContent(root: HTMLElement): () => void {
  const pending = new Map<HTMLElement, () => void>();
  snapshots.set(root, pending);
  return () => {
    snapshots.delete(root);
    for (const [content, replace] of pending) if (content.isConnected) replace();
  };
}

export function deferPanelReplacement(content: HTMLElement, replace: () => void): boolean {
  for (let parent: HTMLElement | null = content; parent; parent = parent.parentElement) {
    const pending = snapshots.get(parent);
    if (!pending) continue;
    pending.set(content, replace);
    return true;
  }
  return false;
}
