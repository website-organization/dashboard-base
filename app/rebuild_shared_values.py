import json
from collections import Counter

from app.source_function_inventory import inventory_digest


class SharedOriginalValues:
    def __init__(self, capabilities):
        self.counts = Counter()
        self.values = {}
        self.names = {}
        for capability in capabilities:
            self.visit(capability["source"])

    def visit(self, value):
        if not isinstance(value, (dict, list, str)):
            return
        if len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()) >= 512:
            self.counts[inventory_digest(value)] += 1
        if isinstance(value, dict):
            for child in value.values():
                self.visit(child)
        elif isinstance(value, list):
            for child in value:
                self.visit(child)

    def reference(self, value):
        if not isinstance(value, (dict, list, str)):
            return None
        digest = inventory_digest(value)
        if self.counts[digest] < 2:
            return None
        if digest not in self.names:
            name = "v" + str(len(self.names))
            self.names[digest] = name
            self.values[name] = value
        return {"shared": self.names[digest]}

    def retained_values(self, capabilities):
        names = set()

        def visit(value):
            if set(value) == {"shared"}:
                names.add(value["shared"])
            elif set(value) == {"object"}:
                for child in value["object"].values():
                    visit(child)
            elif set(value) == {"array"}:
                for child in value["array"]:
                    visit(child)

        for capability in capabilities:
            if "source_tree" in capability:
                visit(capability["source_tree"])
        return {name: value for name, value in self.values.items() if name in names}
