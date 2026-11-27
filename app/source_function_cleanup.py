import re


def remove_function_request(directory, identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("Ungültige eigene Funktionsauftragskennung")
    for suffix in [".json", ".functions", ".functions.pending"]:
        (directory / (identifier + suffix)).unlink(missing_ok=True)
