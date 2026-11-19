from app.source_function_inventory import inventory_digest


def validate_form_structure(value, contract, attested=True):
    keys = {"id", "case_id", "contract_sha256", "receipt", "fields"} | ({"comparison"} if attested else set())
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError("Formularnachweis benötigt seine vollständigen eigenen Angaben")
    if any(value[key] != contract[key] for key in ["id", "case_id", "contract_sha256"]):
        raise ValueError("Formularnachweis gehört nicht zum aktuellen Originalvertrag und Browserfall")
    if not isinstance(value["receipt"], str) or not 0 < len(value["receipt"]) <= 8192:
        raise ValueError("Formularnachweis benötigt eine begrenzte signierte Serverbestätigung")
    fields = value["fields"]
    allowed = {field["name"] for field in contract["fields"] if field.get("name") and not field.get("disabled")} - {"f_sicherheitscode"}
    if not isinstance(fields, dict) or not fields or set(fields) - allowed or len(fields) > 128:
        raise ValueError("Formularnachweis besitzt keine eindeutigen Original-Eingabefelder")
    if any(not isinstance(name, str) or not isinstance(content, str) or not content or len(content) > 8000 for name, content in fields.items()):
        raise ValueError("Formularnachweis enthält ungültige Eingaben")
    if sum(map(len, fields.values())) > 16000:
        raise ValueError("Formularnachweis überschreitet die Eingabegrenze")
    if attested and (
        value["comparison"] != {"policy": 1, "status": "PASSED", "fields_sha256": inventory_digest(fields)}
        or type(value["comparison"].get("policy")) is not int
    ):
        raise ValueError("Unabhängig geprüfte signierte Formularbestätigung fehlt")
    return value


def validate_form_view(values, contracts, attested=True):
    if not isinstance(values, list) or len(values) != len(contracts):
        raise ValueError("Browseransicht besitzt fehlende oder fremde Formularnachweise")
    identifiers = [value.get("id") for value in values if isinstance(value, dict)]
    if len(identifiers) != len(values) or len(set(identifiers)) != len(identifiers) or set(identifiers) != set(contracts):
        raise ValueError("Browseransicht besitzt doppelte oder ungeklärte Originalformulare")
    for value in values:
        validate_form_structure(value, contracts[value["id"]], attested)
