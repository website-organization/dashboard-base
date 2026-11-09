from app.agent_clarification import AgentClarification
from app.agent_files import AgentFileError, AgentFileLimitError, AgentResponseError, scoped_changes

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
        "media": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "url": {"type": "string"}},
                "required": ["path", "url"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["files", "delete", "media"],
    "additionalProperties": False,
}


def response_schema(portal=False):
    if not portal:
        return change_schema
    return {
        **change_schema,
        "properties": {**change_schema["properties"], "question": {"type": ["string", "null"], "maxLength": 300}},
        "required": [*change_schema["required"], "question"],
    }


def validated_response(response, slug, portal=False):
    if not portal:
        return scoped_changes(response, slug)
    if not isinstance(response, dict) or set(response) != {"files", "delete", "media", "question"}:
        raise AgentFileError("Die strukturierte Portalantwort ist unvollständig")
    question = response["question"]
    if question is not None:
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 300 or any(ord(character) < 32 for character in question):
            raise AgentFileError("Eine einzelne kurze Rückfrage ist erforderlich")
        if any(response[name] != [] for name in ("files", "delete", "media")):
            raise AgentFileError("Eine Rückfrage darf keine unbestätigten Dateiänderungen enthalten")
        raise AgentClarification(question.strip())
    return scoped_changes({name: value for name, value in response.items() if name != "question"}, slug)


def parse_response(response, slug, portal=False):
    try:
        return validated_response(response, slug, portal)
    except AgentFileLimitError:
        raise
    except AgentFileError as error:
        raise AgentResponseError(str(error)) from None
