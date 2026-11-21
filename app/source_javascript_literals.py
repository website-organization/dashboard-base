import math
import re

from app.source_panorama_references import panorama_literal

quoted_literal = re.compile(r'"(?:[^"\\\r\n]|\\.)*"|\'(?:[^\'\\\r\n]|\\.)*\'')
number_literal = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
identifier_literal = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
spacing = re.compile(r"(?:\s+|//[^\r\n]*|/\*.*?\*/)+", re.DOTALL)


class JavascriptLiteral:
    def __init__(self, text, position=0):
        if not isinstance(text, str) or len(text) > 1048576 or type(position) is not int or not 0 <= position <= len(text):
            raise ValueError("Originaldaten benötigen einen begrenzten tatsächlichen Skriptausschnitt")
        self.text, self.position, self.nodes = text, position, 0

    def skip(self):
        if match := spacing.match(self.text, self.position):
            self.position = match.end()

    def token(self, value):
        self.skip()
        if not self.text.startswith(value, self.position):
            raise ValueError("Originalskript enthält ausführbare oder nicht vollständig erfasste Daten")
        self.position += len(value)

    def node(self, depth):
        self.nodes += 1
        if self.nodes > 8192 or depth > 32:
            raise ValueError("Originalskriptdaten überschreiten die begrenzte Datentiefe oder Positionsmenge")

    def value(self, depth=0):
        self.node(depth)
        self.skip()
        if self.text.startswith("{", self.position):
            return self.object(depth + 1)
        if self.text.startswith("[", self.position):
            return self.array(depth + 1)
        if match := quoted_literal.match(self.text, self.position):
            self.position = match.end()
            return panorama_literal(match[0])
        if match := number_literal.match(self.text, self.position):
            if len(match[0]) > 64:
                raise ValueError("Originalskriptdaten benötigen begrenzte tatsächliche Zahlen")
            self.position = match.end()
            value = float(match[0]) if any(character in match[0] for character in ".eE") else int(match[0])
            if not math.isfinite(value):
                raise ValueError("Originalskriptdaten benötigen endliche tatsächliche Zahlen")
            return value
        if match := identifier_literal.match(self.text, self.position):
            self.position = match.end()
            if match[0] in {"null", "undefined", "true", "false"}:
                return {"null": None, "undefined": None, "true": True, "false": False}[match[0]]
        raise ValueError("Originalskriptdaten dürfen ausschließlich vollständig begrenzte Datenliterale enthalten")

    def object(self, depth):
        self.token("{")
        result = {}
        while True:
            self.skip()
            if self.text.startswith("}", self.position):
                self.position += 1
                return result
            match = quoted_literal.match(self.text, self.position) or identifier_literal.match(self.text, self.position)
            if match is None:
                raise ValueError("Originalskriptdaten benötigen eindeutige statische Objektschlüssel")
            self.position = match.end()
            key = panorama_literal(match[0]) if match[0].startswith(('"', "'")) else match[0]
            if key in result or key in {"__proto__", "constructor", "prototype"}:
                raise ValueError("Originalskriptdaten enthalten doppelte oder unzulässige Objektschlüssel")
            self.token(":")
            result[key] = self.value(depth)
            self.skip()
            if self.text.startswith("}", self.position):
                continue
            self.token(",")

    def array(self, depth):
        self.token("[")
        result = []
        while True:
            self.skip()
            if self.text.startswith("]", self.position):
                self.position += 1
                return result
            if self.text.startswith(",", self.position):
                self.node(depth)
                result.append(None)
                self.position += 1
                continue
            result.append(self.value(depth))
            self.skip()
            if self.text.startswith("]", self.position):
                continue
            self.token(",")


def javascript_data_calls(text, name):
    pattern = re.compile(r"(?<![\w$.])" + re.escape(name) + r"\s*\(")
    result = []
    for match in pattern.finditer(text):
        parser = JavascriptLiteral(text, match.end())
        result.append(parser.value())
        parser.token(")")
    return result


def javascript_data_literal(text):
    parser = JavascriptLiteral(text)
    value = parser.value()
    parser.skip()
    if parser.position != len(text):
        raise ValueError("Originalskriptdaten enthalten zusätzlichen ausführbaren Inhalt")
    return value
