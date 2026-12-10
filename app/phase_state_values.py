import json
from copy import deepcopy

from app.phase_state_files import PhaseStateFiles

json_styles = {
    "plain": {"ensure_ascii": False},
    "pretty": {"ensure_ascii": False, "indent": 2},
    "ascii": {"ensure_ascii": True},
    "compact": {"ensure_ascii": False, "separators": (",", ":")},
    "compact_ascii": {"ensure_ascii": True, "separators": (",", ":")},
}
reference_key = "__phase_data_reference__"


class PhaseStateValues:
    def __init__(self, directory, manifest, state=None, excluded_fields=()):
        self.files = PhaseStateFiles(directory, manifest, state)
        self.cache = {}
        self.excluded_fields = frozenset(excluded_fields)

    def reference(self, value, kind="json", style=None):
        content = value.encode("utf-8") if kind == "text" else json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()
        entry = {**self.files.store(content), "kind": kind}
        if style:
            entry["style"] = style
        return {reference_key: entry}

    def pack(self, value):
        if isinstance(value, str):
            if len(value.encode("utf-8")) < 8192:
                return value
            if value.startswith(("{", "[")):
                try:
                    parsed = json.loads(value)
                except ValueError:
                    parsed = None
                if isinstance(parsed, (dict, list)):
                    for style, options in json_styles.items():
                        if json.dumps(parsed, **options) == value:
                            return self.reference(self.pack(parsed), "json-string", style)
            return self.reference(value, "text")
        if isinstance(value, dict):
            if set(value) == {reference_key}:
                return self.reference([[key, self.pack(entry)] for key, entry in value.items()], "literal-dict")
            packed = {key: self.pack(entry) for key, entry in value.items()}
        elif isinstance(value, list):
            packed = [self.pack(entry) for entry in value]
        else:
            return value
        content = json.dumps(packed, ensure_ascii=True, separators=(",", ":")).encode()
        return self.reference(packed) if len(content) >= 8192 else packed

    def unpack(self, value):
        if isinstance(value, dict) and set(value) == {reference_key}:
            entry = value[reference_key]
            key = entry["sha256"], entry["kind"], entry.get("style")
            if key not in self.cache:
                content = self.files.read(entry)
                if entry["kind"] == "text":
                    restored = content.decode("utf-8")
                else:
                    literal = entry["kind"] in {"literal-dict", "json-string"} and self.excluded_fields
                    decoder = PhaseStateValues(self.files.directory, self.files.manifest) if literal else self
                    restored = decoder.unpack(json.loads(content))
                    if entry["kind"] == "literal-dict":
                        restored = dict(restored)
                    if entry["kind"] == "json-string":
                        restored = json.dumps(restored, **json_styles[entry["style"]])
                self.cache[key] = restored
            return deepcopy(self.cache[key])
        if isinstance(value, dict):
            return {key: self.unpack(entry) for key, entry in value.items() if key not in self.excluded_fields}
        if isinstance(value, list):
            return [self.unpack(entry) for entry in value]
        return value
