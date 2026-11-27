from pathlib import Path
import hashlib


def browser_program_identity():
    root = Path(__file__).parents[1]
    locations = [root / "browser", root / "dist" / "mock-browser" / "browser"]
    paths = [path for location in locations for path in location.rglob("*") if path.is_file() and path.suffix in {".ts", ".js", ".json"}]
    paths.extend(
        root / name
        for name in (
            "package.json",
            "package-lock.json",
            "node_modules/playwright/package.json",
            "node_modules/playwright-core/package.json",
            "node_modules/playwright-core/browsers.json",
        )
    )
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(paths) if path.is_file()}


def function_program_files():
    directory = Path(__file__).parent
    prefixes = ("function_", "source_function_", "presentation_", "panorama_")
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(directory.glob("*.py")) if path.name.startswith(prefixes)}
