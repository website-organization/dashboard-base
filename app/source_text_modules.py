import json

from app.source_text_constants import constant_path


def original_text_module(page, position, files):
    path = constant_path(page, position)
    value = json.loads(files[path]["content"])
    parts = value["parts"] if isinstance(value, dict) else [path.rsplit("/", 1)[1]]
    lines = [f'import part{index} from "./{name}";' for index, name in enumerate(parts)]
    if len(parts) == 1:
        lines.append('export default part0.join("");')
    else:
        lines.extend(["const chunks = [", *(f"  ...part{index}," for index in range(len(parts))), "];", 'export default chunks.join("");'])
    return {"path": path.removesuffix(".json") + ".ts", "content": "\n".join(lines) + "\n"}
