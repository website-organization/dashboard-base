export function coalescedRefresh(load: () => Promise<void>, parameters: () => unknown): () => Promise<void> {
  const pending = new Map<string, Promise<void>>();
  function refresh(): Promise<void> {
    const requested = JSON.stringify(parameters());
    const existing = pending.get(requested);
    if (existing) return existing;
    const result = load().finally(() => {
      pending.delete(requested);
    });
    pending.set(requested, result);
    return result;
  }
  return refresh;
}
