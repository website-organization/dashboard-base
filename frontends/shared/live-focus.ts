export function retainLiveFocus(container: HTMLElement): () => void {
  const active = document.activeElement;
  if (!(active instanceof HTMLElement) || !container.contains(active)) return () => undefined;
  const identifier = active.id;
  const name = active.getAttribute("name");
  const row = active.closest("tr");
  const controls = "a, button, input, select, textarea, summary";
  const position = row ? [...row.querySelectorAll(controls)].indexOf(active) : -1;
  const selection =
    active instanceof HTMLTextAreaElement ||
    (active instanceof HTMLInputElement && ["text", "search", "tel", "url", "password"].includes(active.type))
      ? ([active.selectionStart, active.selectionEnd, active.selectionDirection ?? "none"] as const)
      : null;
  const scroll = { top: active.scrollTop, left: active.scrollLeft };
  return () => {
    if (!container.isConnected) return;
    if (document.activeElement === active || (document.activeElement !== document.body && document.activeElement !== active)) return;
    const target = active.isConnected
      ? active
      : identifier
        ? document.getElementById(identifier)
        : row?.id
          ? document.getElementById(row.id)?.querySelectorAll<HTMLElement>(controls)[position]
          : name
            ? [...container.querySelectorAll<HTMLInputElement>("input")].find(
                (input) => input.name === name && (!(active instanceof HTMLInputElement) || input.value === active.value),
              )
            : undefined;
    target?.focus({ preventScroll: true });
    if (selection && (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement)) target.setSelectionRange(...selection);
    if (target) {
      target.scrollTop = scroll.top;
      target.scrollLeft = scroll.left;
    }
  };
}
