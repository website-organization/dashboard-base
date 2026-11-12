export function e2eDialogFocus(dialog: HTMLDialogElement): void {
  dialog.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const candidates = [...dialog.querySelectorAll<HTMLElement>("button, a[href], input, select, textarea, summary, [tabindex]")];
    const items = candidates.filter((item) => item.tabIndex >= 0 && !item.matches(":disabled") && item.getClientRects().length > 0);
    const target =
      event.shiftKey && document.activeElement === items[0]
        ? items.at(-1)
        : !event.shiftKey && document.activeElement === items.at(-1)
          ? items[0]
          : undefined;
    if (target) {
      event.preventDefault();
      target.focus();
    }
  });
}
