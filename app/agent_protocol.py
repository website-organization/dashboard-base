change_schema = {
    "type": "object",
    "properties": {
        "files": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
        "delete": {"type": "array", "maxItems": 200, "items": {"type": "string"}},
    },
    "required": ["files", "delete"],
    "additionalProperties": False,
}
