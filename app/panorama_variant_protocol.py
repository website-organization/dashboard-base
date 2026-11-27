from app.agent_errors import CodexExecutionError

variant_flags = {"same_original_capture", "scene_information_preserved", "cube_orientation_preserved", "sharpness_improved", "uncertain"}


def variant_result(value, keys):
    if not isinstance(value, dict) or set(value) != {"faces"} or not isinstance(value["faces"], dict) or set(value["faces"]) != set(keys):
        raise CodexExecutionError("Originalwürfel-Vergleich gehört nicht vollständig zu seinen Flächen")
    for item in value["faces"].values():
        if not isinstance(item, dict) or set(item) != variant_flags | {"observations"} or any(type(item[key]) is not bool for key in variant_flags):
            raise CodexExecutionError("Originalwürfel benötigt alle unabhängigen faktischen Vergleichsergebnisse")
        observations = item["observations"]
        if (
            not isinstance(observations, list)
            or not 1 <= len(observations) <= 8
            or any(not isinstance(text, str) or not 0 < len(text) <= 600 for text in observations)
        ):
            raise CodexExecutionError("Originalwürfel-Vergleich benötigt konkrete begrenzte Beobachtungen")
    return value["faces"]


def variant_status(readings):
    if any(len(values) < 2 for values in readings.values()):
        return "PROPOSED"
    return (
        "APPROVED"
        if all(
            all(value[key] for key in variant_flags - {"uncertain"}) and not value["uncertain"] for values in readings.values() for value in values
        )
        else "BLOCKED"
    )
