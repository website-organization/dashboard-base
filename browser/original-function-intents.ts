import type { OriginalDom } from "./original-types.js";
import type { OriginalInteractions } from "./original-interactions.js";

export function originalFunctionIntents(document: OriginalDom): OriginalInteractions {
  const functions = document.controls.map((control, index) => {
    const attributes = control.attributes;
    let behavior: string | null = null;
    if (control.tag === "a" && attributes.href && !attributes.href.trim().toLowerCase().startsWith("javascript:"))
      behavior = `Verknüpftes Ziel öffnen: ${attributes.href}`;
    else if (control.tag === "form" && attributes.action) behavior = `Formulardaten an ${attributes.action} übergeben`;
    else if (control.tag === "summary") behavior = "Zugehörigen aufklappbaren Inhaltsbereich öffnen und schließen";
    else if (control.tag === "select") behavior = "Eine der vorgegebenen Optionen auswählen";
    else if (control.tag === "input" && ["checkbox", "radio"].includes(attributes.type)) behavior = "Vorgegebene Auswahl ändern";
    else if (["audio", "video"].includes(control.tag) && "controls" in attributes) behavior = "Zugehöriges Medium abspielen und steuern";
    else if (attributes["aria-controls"] && ["tab", "button"].includes(attributes.role ?? control.tag))
      behavior = `Zugeordneten Inhaltsbereich bedienen: ${attributes["aria-controls"]}`;
    return { control: index, status: behavior ? ("DECLARED" as const) : ("UNRESOLVED" as const), intended_behavior: behavior, evidence: control };
  });
  return {
    policy: 2,
    scope: "FUNCTION_INTENT",
    execution_verified: false,
    functions,
    complete: true,
    states: [],
    pending: 0,
    continuation: [],
    observed: [],
    queued: [],
    omitted: 0,
    previous_sha256: null,
    limitations: ["FUNCTION_INTENT_ONLY", "NO_ORIGINAL_EXECUTION_PROOF", "UNRESOLVED_INTENTS_REQUIRE_SOURCE_INTERPRETATION"],
  };
}
