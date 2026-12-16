maximum_implementation_input_characters = 1_048_576


def goal_tools():
    string = {"type": "string"}
    paths = {"type": "array", "items": string, "minItems": 1}
    entry = {"type": "object", "properties": {"path": string, "content": string}, "required": ["path", "content"]}
    definitions = [
        ("list_website_files", "List this website's files and current reservations.", {}),
        (
            "read_website_file",
            "Read a website file, including shared components; use ranges for long files.",
            {"path": string, "offset": {"type": "integer", "minimum": 0}, "limit": {"type": "integer", "minimum": 1, "maximum": 32768}},
        ),
        (
            "read_implementation_input",
            f"Read up to {maximum_implementation_input_characters} characters. Concatenate content until has_more=false before parsing JSON.",
            {
                "name": string,
                "offset": {"type": "integer", "minimum": 0},
                "limit": {"type": "integer", "minimum": 1, "maximum": maximum_implementation_input_characters},
            },
        ),
        (
            "inspect_website_image",
            "Read a raster image through the runner, without filesystem sandbox helpers. box=null previews; box=[x,y,w,h] shows original pixels.",
            {
                "path": string,
                "box": {"type": ["array", "null"], "items": {"type": "integer"}, "minItems": 4, "maxItems": 4},
                "frame": {"type": "integer", "minimum": 0},
            },
        ),
        ("claim_files", "Atomically reserve files before editing; busy files remain owned by another goal.", {"paths": paths}),
        ("release_files", "Release your reservations so other goals may edit these files.", {"paths": paths}),
        (
            "write_website_files",
            "Save reserved files. Concrete validation errors are returned for correction.",
            {"files": {"type": "array", "items": entry}, "delete": {"type": "array", "items": string}},
        ),
        (
            "prepare_original_texts",
            "Create unchanged source-text data; returns usage with originalText(page, position).",
            {"page": {"type": "integer"}, "positions": {"type": "array", "items": {"type": "integer"}, "minItems": 1}},
        ),
        ("validate_implementation", "Validate your React entry and its dependencies. Fix all returned errors before completing the goal.", {}),
        ("wait_for_files", "Wait without additional model calls until another goal has written shared files.", {"paths": paths}),
    ]
    return [
        {
            "type": "function",
            "name": name,
            "description": description,
            "inputSchema": {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False},
        }
        for name, description, properties in definitions
    ]
