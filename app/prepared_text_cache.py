import hashlib
import re

from app.agent_files import AgentFileError, website_path, website_text
from app.prepared_text_formatter import prepared_formatter_identity, run_prepared_formatter


def prepared_text_cache(review):
    state = review.get("prepared_text_formatting")
    if state is None:
        return None
    if not isinstance(state, dict) or set(state) != {"policy", "formatter", "files"} or type(state["policy"]) is not int or state["policy"] != 1:
        raise AgentFileError("Vorbereitete Texte benötigen ihren vollständigen eigenen Formatierungsnachweis")
    identity = state["formatter"]
    if not isinstance(identity, dict) or set(identity) != {"policy", "version", "source_sha256"} or identity["policy"] != 1:
        raise AgentFileError("Vorbereitete Texte benötigen ihren eindeutigen Root-Formatter")
    if not isinstance(identity["version"], str) or not re.fullmatch(r"[a-f0-9]{64}", identity.get("source_sha256", "")):
        raise AgentFileError("Vorbereitete Texte benötigen einen gültigen Root-Formatierungsstand")
    if not isinstance(state["files"], dict) or len(state["files"]) > 1000:
        raise AgentFileError("Vorbereitete Texte besitzen keinen begrenzten vollständigen Dateibestand")
    for name, entry in state["files"].items():
        website_path(name)
        if not isinstance(entry, dict) or set(entry) != {"input_sha256", "sha256", "content"}:
            raise AgentFileError("Vorbereitete Textdatei besitzt keinen vollständigen Formatierungsnachweis")
        if any(not isinstance(entry[key], str) or not re.fullmatch(r"[a-f0-9]{64}", entry[key]) for key in ["input_sha256", "sha256"]):
            raise AgentFileError("Vorbereitete Textdatei besitzt keine eindeutige Herkunft")
        content = website_text(entry["content"])
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise AgentFileError("Vorbereitete Textdatei wurde seit ihrer Formatierung verändert")
    return state


def canonical_prepared_files(review, files):
    state = prepared_text_cache(review)
    if state is None:
        return files
    result = {}
    for name, content in files.items():
        entry = state["files"].get(name)
        if entry is None or entry["input_sha256"] != hashlib.sha256(website_text(content)).hexdigest():
            raise AgentFileError("Vorbereitetes Originalmodul gehört nicht mehr zu seiner geprüften Rohvorlage")
        result[name] = entry["content"]
    return result


def prepare_canonical_text(progress, workspace, files, repository=None):
    if repository is None:
        return canonical_prepared_files(progress.state, files)
    if repository.slug != workspace.slug:
        raise AgentFileError("Vorbereitete Formatierung gehört zu einer anderen Website")
    repository.prepare()
    identity = prepared_formatter_identity(repository)
    prior = prepared_text_cache(progress.state)
    cached = dict(prior["files"]) if prior and prior["formatter"] == identity else {}
    inputs = {website_path(name): hashlib.sha256(website_text(content)).hexdigest() for name, content in files.items()}
    pending = {name: content for name, content in files.items() if cached.get(name, {}).get("input_sha256") != inputs[name]}
    if pending:
        progress.verify()
        formatted = run_prepared_formatter(repository, workspace, pending, identity)
        for name, content in formatted.items():
            digest = hashlib.sha256(website_text(content)).hexdigest()
            cached[name] = {"input_sha256": inputs[name], "sha256": digest, "content": content}
    active = set(workspace.inventory()) | set(files)
    state = {"policy": 1, "formatter": identity, "files": {name: entry for name, entry in cached.items() if name in active}}
    if state != prior:
        progress.verify(lock=True)
        progress.save(progress.state["stage"], prepared_text_formatting=state)
    return canonical_prepared_files(progress.state, files)


def prepared_format_metadata(review, names):
    state = prepared_text_cache(review)
    if state is None:
        return None
    selected = {name: {key: entry[key] for key in ["input_sha256", "sha256"]} for name, entry in state["files"].items() if name in names}
    return {"policy": 1, "formatter": state["formatter"], "files": selected}


def verify_prepared_text_files(review, workspace):
    state = prepared_text_cache(review)
    if state is None:
        return
    prefixes = [
        entry["module"].rsplit("/", 1)[0] + "/"
        for field in ["panorama_bindings", "catalog_bindings", "map_bindings", "interaction_bindings"]
        for entry in review.get(field, [])
    ]
    for name, entry in state["files"].items():
        if not any(name.startswith(prefix) for prefix in prefixes):
            continue
        path = workspace.site / name
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise AgentFileError("Vorbereitetes Originalmodul wurde nach seiner gebundenen Root-Formatierung verändert")
