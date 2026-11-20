from itertools import pairwise


def validate_panorama_loading_proof(value, tour):
    expected = tour.get("loading")
    if expected is None:
        return
    fields = {"label", "scene", "percentages", "closed", "completion_after_resources"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Ursprünglicher Rundgangs-Ladezustand benötigt seinen vollständigen eigenen Laufzeitnachweis")
    if value["label"] != expected["label"] or value["scene"] != tour["initial"]:
        raise ValueError("Rundgangs-Ladenachweis gehört zu einem anderen Originalzustand")
    values = value["percentages"]
    if not isinstance(values, list) or not 3 <= len(values) <= 8 or any(type(number) is not int for number in values):
        raise ValueError("Rundgangs-Ladenachweis benötigt begrenzte tatsächlich beobachtete Fortschritte")
    if values[0] != 0 or values[-1] != 100 or any(not 0 <= left < right <= 100 for left, right in pairwise(values)):
        raise ValueError("Rundgangs-Ladefortschritt oder tatsächlicher Abschluss fehlt")
    if value["closed"] is not True or value["completion_after_resources"] is not True:
        raise ValueError("Rundgangs-Ladeanzeige muss schließbar sein und erst nach den Ressourcen abschließen")
