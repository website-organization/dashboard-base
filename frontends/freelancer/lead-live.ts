import { element, showError } from "../shared/elements";
import { liveView } from "../shared/live-view";

export function liveLeads(options: {
  busy: () => boolean;
  version: () => string;
  refresh: () => Promise<void>;
  draw: () => void;
  statistics: () => void;
}): void {
  liveView({
    element: element("#application"),
    tables: ["targets", "lead_assignments", "lead_decisions", "users", "customers", "invoices", "payments", "domains"],
    refresh: async () => {
      while (options.busy()) await new Promise<void>((resolve) => window.setTimeout(resolve, 50));
      const before = options.version();
      await options.refresh();
      while (options.busy()) await new Promise<void>((resolve) => window.setTimeout(resolve, 50));
      options.statistics();
      if (before !== options.version()) options.draw();
    },
    failed: showError,
  });
}
