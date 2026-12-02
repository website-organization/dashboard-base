import ast
import hashlib
from pathlib import Path

check_modules = {
    "capture": ("pipeline_source_checks", "website_form_transfer"),
    "planning": ("pipeline_source_checks",),
    "implementation": ("implementation_check",),
    "formatting": ("agent_files", "prepared_text_cache", "website_repository"),
    "media": ("media_inventory_check",),
    "static_media_references": ("media_references",),
    "content": ("source_preservation", "update_validation", "function_download_files", "website_form_transfer"),
    "lint": ("website_repository",),
    "technical_cleanup": ("technical_cleanup_release",),
}


def acceptance_code_dependencies(name):
    root = Path(__file__).parent
    pending = [root / (module + ".py") for module in check_modules.get(name, ())]
    if not pending:
        return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in root.rglob("*.py")}
    selected = {}
    while pending:
        path = pending.pop()
        if path in selected or not path.is_file():
            continue
        content = path.read_bytes()
        selected[path] = hashlib.sha256(content).hexdigest()
        tree = ast.parse(content)
        for node in ast.walk(tree):
            modules = [entry.name for entry in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level:
                    module = ".".join(["app", *path.relative_to(root).parts[:-1], module]).rstrip(".")
                modules.extend([module, *(module + "." + entry.name for entry in node.names)])
            for module in modules:
                if module.startswith("app."):
                    target = root.joinpath(*module.split(".")[1:])
                    pending.append(target.with_suffix(".py") if target.with_suffix(".py").is_file() else target / "__init__.py")
    return {str(path.relative_to(root)): digest for path, digest in selected.items()}
