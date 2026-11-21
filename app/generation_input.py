import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError
from app.assessment_documents import prepare_assessment_documents


@contextmanager
def generation_input(workspace, payload, command):
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False).encode()
    if len(encoded) > 64 * 1024 * 1024:
        raise AgentFileError("Generierungsauftrag benötigt kleinere vollständige Erstellungsabschnitte")
    if len(encoded) <= 1048576:
        yield encoded, command, None
        return
    with TemporaryDirectory(prefix="generation-documents-", dir=workspace.root) as directory:
        encoded, command, bundle = prepare_assessment_documents(Path(directory), payload, command)
        yield encoded, command, bundle


def verify_generation_delivery(bundle, payload):
    if bundle is None:
        return
    try:
        bundle.verify_delivery(payload)
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise AgentFileError("Generierungsdokumente wurden verändert oder nicht vollständig gelesen") from error
