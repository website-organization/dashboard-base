from pathlib import Path

import yaml


def bundle_openapi(source: Path, destination: Path):
    root = yaml.safe_load(source.read_text())

    def resolve(value, location):
        if isinstance(value, list):
            return [resolve(item, location) for item in value]
        if not isinstance(value, dict):
            return value
        if "$ref" not in value:
            return {key: resolve(item, location) for key, item in value.items()}
        reference = value["$ref"]
        if reference.startswith("#"):
            return value
        filename, _, pointer = reference.partition("#")
        target = (location.parent / filename).resolve()
        if target.parent.name == "schemas":
            return {"$ref": f"#/components/schemas/{target.stem}"}
        content = yaml.safe_load(target.read_text())
        for key in pointer.strip("/").split("/") if pointer else []:
            content = content[key.replace("~1", "/").replace("~0", "~")]
        return resolve(content, target)

    for name, value in root["components"]["schemas"].items():
        path = source.parent / value["$ref"]
        root["components"]["schemas"][name] = resolve(yaml.safe_load(path.read_text()), path)
    destination.write_text(yaml.safe_dump(resolve(root, source), sort_keys=False, allow_unicode=True, width=140))
