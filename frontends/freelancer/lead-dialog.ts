import { element } from "../shared/elements";

export function leadDialog(): HTMLDialogElement {
  const dialog = element<HTMLDialogElement>("#lead-dialog");
  const mobile = matchMedia("(max-width: 767px)");
  element("#process-leads").addEventListener("click", () => {
    if (!dialog.open && mobile.matches) dialog.showModal();
  });
  mobile.addEventListener("change", () => {
    if (!mobile.matches && dialog.open) dialog.close();
  });
  return dialog;
}
