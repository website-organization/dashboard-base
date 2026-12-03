import json
from copy import deepcopy

from app.agent_assessment import assess_source_functions
from app.function_plan_schema import strict_object
from app.website_mapping_policy import mapping_model_options
from app.website_planning_instructions import design_reference_instructions
from app.website_planning_schema import design_schema
from app.website_planning_validation import validate_schema


def phase_patch_schema(classified=False):
    text = {"type": "string"}
    change = strict_object({"path": text, "value_json": text, "remove": {"type": "boolean"}})
    finding = strict_object({"problem": {"type": "string", "minLength": 1}, "expected": text, "evidence": text})
    if classified:
        finding["properties"]["status"] = {"type": "string", "enum": ["OPEN", "DOCUMENTED"]}
        finding["required"].append("status")
    return strict_object({"changes": {"type": "array", "items": change}, "findings": {"type": "array", "items": finding}})


def apply_phase_patch(baseline, changes):
    result = deepcopy(baseline)
    for change in changes:
        path = change["path"]
        if not path.startswith("/") or "\x00" in path:
            raise ValueError("Phasenänderung benötigt einen gültigen JSON-Pointer")
        parts = [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]
        if parts[0] == "state":
            raise ValueError("Phasenänderung darf keine internen Ablaufdaten überschreiben")
        target = result
        for part in parts[:-1]:
            target = target[int(part)] if isinstance(target, list) and part.isdecimal() else target[part]
        key = parts[-1]
        if isinstance(target, list):
            if key == "-" and not change["remove"]:
                target.append(json.loads(change["value_json"]))
            elif key.isdecimal() and int(key) < len(target):
                if change["remove"]:
                    del target[int(key)]
                else:
                    target[int(key)] = json.loads(change["value_json"])
            else:
                raise ValueError("Phasenänderung verweist auf keinen gültigen Listeneintrag")
        elif isinstance(target, dict):
            if change["remove"]:
                target.pop(key)
            else:
                target[key] = json.loads(change["value_json"])
        else:
            raise ValueError("Phasenänderung benötigt eine vorhandene Objekt- oder Listenposition")
    return result


def corrected_phase_data(context, *, visual_context=None, image_documents=()):
    baseline = next((entry["context_data"] for entry in context["instructions"] if "context_data" in entry), {})
    prompt = {
        "instructions": "Setze ausschließlich die an diese Phase gerichteten Anweisungen um. Verwende nur die mitgelieferten "
        "Anweisungen und die Ergebnisse vorangegangener Phasen derselben Schleife. Benötigte frühere Informationen stehen "
        "ausdrücklich unter context_data in den Anweisungen. Liefere gezielte JSON-Pointer-Änderungen an diesem Ausgangsergebnis. "
        "Erhalte alle nicht betroffenen Informationen. Dokumentiere ungeklärte Probleme als findings. Erfinde keine Originalbelege.",
        "context": context,
    }
    if context.get("phase") == 2:
        prompt.update(phase_contract=design_reference_instructions, phase_result_schema={"design": design_schema()})
        prompt.update(visual_context or {})
    schema = phase_patch_schema(classified=context.get("phase") == 2)
    options = mapping_model_options if context.get("phase") == 3 else {}
    response = assess_source_functions(prompt, schema, document_input=True, image_documents=image_documents, **options)
    validate_schema(response, schema)
    return apply_phase_patch(baseline, response["changes"]), response["findings"]
