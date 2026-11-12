import ast
import json
import subprocess
from collections import Counter
from pathlib import Path


def callable_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return callable_name(node.value) + "." + node.attr
    return "<dynamic>"


def definitions(path, repository, scope):
    source = path.read_text()
    tree = ast.parse(source, filename=str(path))
    imports = sorted({node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)})
    imports += sorted(alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names)
    results = []

    def visit(node, parents=()):
        name = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else None
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calls = sorted({callable_name(child.func) for child in ast.walk(node) if isinstance(child, ast.Call)})
            decorators = [ast.unparse(value) for value in node.decorator_list]
            signals = []
            if any("database.session" in value for value in calls):
                signals.append("database")
            if any(value.startswith(("subprocess.", "os.exec", "os.system")) for value in calls):
                signals.append("process")
            if any(value.startswith(("Path", "os.open", "open", "shutil.", "tempfile.")) for value in calls):
                signals.append("filesystem-candidate")
            if any(value.startswith(("datetime.now", "time.", "secrets.", "random.")) for value in calls):
                signals.append("clock-or-random")
            if any("require_role" in value for value in decorators):
                signals.append("role-route")
            results.append(
                {
                    "repository": {"hosting": "bievjucs-websites-devops", "website-shared": "bievjucs-websites"}.get(scope, repository.name),
                    "scope": scope,
                    "path": str(path.relative_to(repository)),
                    "name": ".".join((*parents, node.name)),
                    "line": node.lineno,
                    "parameters": [argument.arg for argument in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]],
                    "imports": imports,
                    "calls": calls,
                    "decorators": decorators,
                    "branch_candidates": sum(isinstance(value, (ast.If, ast.IfExp, ast.Try, ast.Match)) for value in ast.walk(node)),
                    "signals": signals,
                    "review_status": "PENDING_BEHAVIOR_GROUP_REVIEW",
                }
            )
        for child in ast.iter_child_nodes(node):
            visit(child, (*parents, name) if name else parents)

    visit(tree)
    return results


def main():
    root = Path.cwd()
    scopes = [(root, root / "app", "backend")]
    hosting = root / "test-sources/hosting"
    scopes.append((hosting, hosting / "controller", "hosting"))
    websites = root / "test-sources/websites"
    scopes.append((websites, websites / "scripts", "website-shared"))
    scopes.append((root.parent / "dashboard-devops", root.parent / "dashboard-devops", "dashboard-operations"))
    functions, files = [], 0
    for repository, directory, scope in scopes:
        for path in sorted(directory.rglob("*.py")):
            if "test_cases" in path.parts:
                continue
            files += 1
            functions.extend(definitions(path, repository, scope))
    frontend = json.loads(subprocess.check_output(["node", "--import", "tsx", "scripts/test_inventory.ts"], text=True))
    functions.extend(frontend["functions"])
    existing = []
    for path in sorted((root / "app/test_cases").glob("*.py")):
        tree = ast.parse(path.read_text())
        existing.extend(
            {"path": str(path.relative_to(root)), "method": node.name}
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
    report = {
        "status": "INVENTORY_REQUIRES_BEHAVIOR_REVIEW",
        "files": files + frontend["files"],
        "functions": functions,
        "scope_counts": dict(Counter(value["scope"] for value in functions)),
        "signal_counts": dict(Counter(signal for value in functions for signal in value["signals"])),
        "existing_tests": existing,
        "limitations": [
            "Signals are static review hints, not proof of purity or coverage.",
            "Nested behavior may be covered by its enclosing rule; no one-test-per-function requirement.",
            "Generated clients and external dependencies excluded; operational shell/YAML reviewed separately.",
        ],
    }
    destination = root / ".local/agent-manual/goal-unit-source-inventory.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({"files": report["files"], "functions": len(functions), "scopes": report["scope_counts"], "existing_tests": len(existing)}))


if __name__ == "__main__":
    main()
