import { sectionLayout } from "./section-navigation";
import { e2eLayout } from "./e2e-layout";
import { e2eCatalogLayout } from "./e2e-catalog-layout";
import { unitLayout } from "./unit-layout";
import { interactiveLayout } from "./interactive-layout";

export const testPanels = [
  { id: "unit", label: "Unit-Tests", content: unitLayout },
  {
    id: "e2e",
    label: "End-to-End-Tests",
    content: e2eLayout(e2eCatalogLayout),
  },
  { id: "interactive", label: "Interaktive Tests", content: interactiveLayout },
];

export const testLayout = sectionLayout("tests", "Testarten", testPanels);
