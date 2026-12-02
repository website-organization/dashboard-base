import html
import json
import re

from app.agent_files import AgentFileError

constant_marker = re.compile(r"\{\{(text|paragraphs|items):([0-9]{1,3}):([0-9]{1,5})(?::([0-9]{1,5}))?\}\}")


def constant_path(page, position):
    return f"source-texts/page-{page}/text-{position}.json"


def constant_files(page, position, value):
    if not isinstance(value, str) or len(value) > 131072:
        raise AgentFileError("Begrenzter unveränderter Quelltextblock erforderlich")
    chunks, pending = [], ""
    for character in value:
        if pending and (len(pending) >= 60 or len(json.dumps(pending + character)) > 130):
            chunks.append(pending)
            pending = ""
        pending += character
    chunks.append(pending)
    groups = [chunks[index : index + 140] for index in range(0, len(chunks), 140)]
    path = constant_path(page, position)
    if len(groups) == 1:
        return [{"path": path, "content": json.dumps(groups[0], indent=2) + "\n"}]
    parts = [f"text-{position}-part-{index + 1}.json" for index in range(len(groups))]
    files = [{"path": path, "content": json.dumps({"parts": parts}, indent=2) + "\n"}]
    directory = path.rsplit("/", 1)[0]
    return files + [
        {"path": directory + "/" + name, "content": json.dumps(group, indent=2) + "\n"} for name, group in zip(parts, groups, strict=True)
    ]


def constant_value(files, page, position):
    path = constant_path(page, position)
    try:
        value = json.loads(files[path])
        if isinstance(value, dict) and set(value) == {"parts"} and isinstance(value["parts"], list) and 1 <= len(value["parts"]) <= 128:
            chunks = []
            for name in value["parts"]:
                if not isinstance(name, str) or not re.fullmatch(r"text-[0-9]+-part-[0-9]+\.json", name):
                    raise ValueError("Ungültige Textteildatei")
                part = json.loads(files[path.rsplit("/", 1)[0] + "/" + name])
                if not isinstance(part, list) or len(part) > 140:
                    raise ValueError("Textteile benötigen Zeichenketten")
                chunks.extend(part)
        else:
            if not isinstance(value, list) or len(value) > 140:
                raise ValueError("Textkonstante benötigt begrenzte Zeichenketten")
            chunks = value
        if not isinstance(chunks, list) or any(not isinstance(chunk, str) or len(chunk) > 60 for chunk in chunks):
            raise ValueError("Textkonstante benötigt begrenzte Zeichenketten")
        text = "".join(chunks)
        if len(text) > 131072:
            raise ValueError("Textkonstante ist zu groß")
        return text
    except (KeyError, ValueError, TypeError, UnicodeError):
        raise AgentFileError("Gebundene Textkonstante fehlt oder ist ungültig", path) from None


def rendered_source_files(files):
    result = dict(files)
    for path, content in files.items():
        if not path.endswith(".html"):
            continue
        text = content.decode("utf-8")
        if any(token in constant_marker.sub("", text) for token in ("{{text:", "{{paragraphs:", "{{items:")):
            raise AgentFileError("Ungültige Textkonstantenreferenz", path)
        expanded_bytes = len(content)

        def replace(match, path=path):
            nonlocal expanded_bytes
            kind, page, start = match[1], int(match[2]), int(match[3])
            end = int(match[4]) if match[4] else start + 1
            if kind == "text" and match[4] or kind != "text" and (not match[4] or not start < end <= start + 10000):
                raise AgentFileError("Ungültiger Textkonstantenbereich", path)
            output = []
            for position in range(start, end):
                value = html.escape(constant_value(files, page, position))
                tag = "p" if kind == "paragraphs" else "li"
                value = value if kind == "text" else f"<{tag}>{value}</{tag}>"
                expanded_bytes += len(value.encode())
                if expanded_bytes > 8 * 1024 * 1024:
                    raise AgentFileError("Zusammengesetzte Seite ist zu groß", path)
                output.append(value)
            return "".join(output)

        result[path] = constant_marker.sub(replace, text).encode()
    return result
