import { offerLayout } from "./offer-layout";
import { billingLayout } from "./billing-layout";
import { sectionLayout, sectionNavigation } from "./section-navigation";

const panels = [
  { id: "offer", label: "Angebot", content: offerLayout },
  { id: "billing", label: "Rechnungssteller", content: billingLayout },
];

export const setupLayout = sectionLayout("setup", "Setup-Bereiche", panels);

export function setupNavigation(): void {
  sectionNavigation("setup", panels);
}
