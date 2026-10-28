import hashlib
import json


def statement_signature(row):
    identity = {**row, "details": {name: value for name, value in row["details"].items() if name != "source"}}
    return hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
