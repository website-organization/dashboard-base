import type { MobileInput } from "../admin/generated/models/MobileInput";

export function bindMobileInput(screen: HTMLImageElement, send: (event: MobileInput) => void) {
  let pointer: number | undefined;
  const point = (e: MouseEvent) => {
    const rect = screen.getBoundingClientRect();
    const x = Math.max(0, Math.min(411, ((e.clientX - rect.left) * 412) / rect.width));
    const y = Math.max(0, Math.min(838, ((e.clientY - rect.top) * 839) / rect.height));
    return { x, y };
  };
  screen.addEventListener("pointerdown", (e) => {
    if (pointer !== undefined || e.button !== 0) return;
    e.preventDefault();
    screen.focus({ preventScroll: true });
    pointer = e.pointerId;
    screen.setPointerCapture(pointer);
    send({ type: "down", ...point(e) });
  });
  screen.addEventListener("pointermove", (e) => {
    if (e.pointerId === pointer) send({ type: "move", ...point(e) });
  });
  const finish = (e: PointerEvent) => {
    if (pointer !== e.pointerId) return;
    pointer = undefined;
    send({ type: "up" });
  };
  screen.addEventListener("pointerup", finish);
  screen.addEventListener("lostpointercapture", finish);
  screen.addEventListener("pointercancel", finish);
  screen.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const unit = e.deltaMode === 1 ? 18 : e.deltaMode === 2 ? 839 : 839 / screen.clientHeight;
      send({ type: "wheel", ...point(e), delta: Math.max(-3000, Math.min(e.deltaY * unit, 3000)) });
    },
    { passive: false },
  );
  screen.addEventListener("dragstart", (e) => e.preventDefault());
  screen.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing || (e.key === "Tab" && e.shiftKey)) return;
    if (e.key.length === 1) send({ type: "text", key: e.key });
    else if (["Backspace", "Delete", "Enter", "Tab", "Escape", "Home", "End", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
      send({ type: "key", key: e.key });
    } else return;
    e.preventDefault();
  });
  screen.addEventListener("paste", (e) => {
    const key = e.clipboardData?.getData("text/plain");
    if (key) {
      e.preventDefault();
      send({ type: "text", key: key.slice(0, 2048) });
    }
  });
}
