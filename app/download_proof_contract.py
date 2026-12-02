import re


def validate_download_structure(value, contract, attested=False, *, sequence_limit=256):
    fields = {"id", "case_id", "contract_sha256", "file", "sha256", "bytes", "filename"} | ({"comparison"} if attested else set())
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Tatsächlicher Downloadnachweis benötigt seine vollständigen eigenen Angaben")
    if any(value[key] != contract[key] for key in ["id", "case_id", "contract_sha256", "sha256", "bytes", "filename"]):
        raise ValueError("Heruntergeladene Datei oder Dateiname entspricht nicht der aktuellen Originalfunktion")
    sequence = r"[0-9]{3}" if sequence_limit is not None else r"[0-9]{3,9}"
    if (
        type(value["bytes"]) is not int
        or not isinstance(value["file"], str)
        or not re.fullmatch(r"[a-f0-9]{32}-(?:1440|390)-download-" + sequence + r"\.bin", value["file"])
    ):
        raise ValueError("Downloadnachweis besitzt keine begrenzte eigene Browserdatei")
    if attested:
        comparison = value["comparison"]
        if comparison != {"policy": 1, "status": "PASSED"} or type(comparison.get("policy")) is not int:
            raise ValueError("Unabhängiger Vergleich der tatsächlich heruntergeladenen Datei fehlt")
    return value


def validate_download_view(values, contracts, attested=True):
    if not isinstance(values, list) or len(values) != len(contracts):
        raise ValueError("Browseransicht besitzt fehlende oder fremde Downloadnachweise")
    identifiers = [value.get("id") for value in values if isinstance(value, dict)]
    if len(identifiers) != len(values) or len(set(identifiers)) != len(identifiers) or set(identifiers) != set(contracts):
        raise ValueError("Browseransicht besitzt doppelte oder ungeklärte Originaldownloads")
    for value in values:
        validate_download_structure(value, contracts[value["id"]], attested=attested)
