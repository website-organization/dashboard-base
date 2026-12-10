def capture_complete(summary):
    return (
        summary.get("intent_complete") is True if summary.get("capture_scope") == "FUNCTION_INTENT" else summary.get("interaction_complete") is True
    )


def validate_function_intents(value, document):
    fields = {
        "policy",
        "scope",
        "execution_verified",
        "functions",
        "complete",
        "states",
        "pending",
        "limitations",
        "continuation",
        "observed",
        "queued",
        "omitted",
        "previous_sha256",
    }
    if set(value) != fields or value.get("policy") != 2 or value.get("scope") != "FUNCTION_INTENT" or value.get("execution_verified") is not False:
        raise ValueError("Funktionsabsichten benötigen einen eindeutigen Nachweis ohne behauptete Originalausführung")
    if value.get("complete") is not True or value.get("states") != [] or value.get("pending") != 0:
        raise ValueError("Funktionsabsichten dürfen keine vollständige Ausführung von Originalzuständen behaupten")
    if (
        any(value.get(key) != [] for key in ("continuation", "observed", "queued"))
        or value.get("omitted") != 0
        or value.get("previous_sha256") is not None
    ):
        raise ValueError("Funktionsabsichten dürfen keinen unerfassten Zustandsgraphen als erledigt ausweisen")
    functions, controls = value.get("functions"), document.get("controls", [])
    if not isinstance(functions, list) or len(functions) != len(controls):
        raise ValueError("Funktionsabsichten müssen alle erfassten Bedienelemente eindeutig zuordnen")
    for index, (function, control) in enumerate(zip(functions, controls, strict=True)):
        if not isinstance(function, dict) or set(function) != {"control", "status", "intended_behavior", "evidence"}:
            raise ValueError("Funktionsabsicht benötigt Bedienelement, Absicht und Originalbeleg")
        if type(function["control"]) is not int or function["control"] != index or function["evidence"] != control:
            raise ValueError("Funktionsabsicht verweist nicht auf das tatsächlich erfasste Bedienelement")
        behavior = function["intended_behavior"]
        if function["status"] == "DECLARED":
            if not isinstance(behavior, str) or not 1 <= len(behavior) <= 8192:
                raise ValueError("Deklarierte Funktionsabsicht benötigt ihre begrenzte belegte Beschreibung")
        elif function["status"] != "UNRESOLVED" or behavior is not None:
            raise ValueError("Unklare Funktionsabsichten müssen ausdrücklich ungeklärt bleiben")
    if value.get("limitations") != ["FUNCTION_INTENT_ONLY", "NO_ORIGINAL_EXECUTION_PROOF", "UNRESOLVED_INTENTS_REQUIRE_SOURCE_INTERPRETATION"]:
        raise ValueError("Funktionsabsichten benötigen ihre tatsächlichen Erfassungsgrenzen")
    return value
