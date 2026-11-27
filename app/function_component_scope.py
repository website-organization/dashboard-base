from app.function_source_dependencies import source_dependency_names


def scoped_function_components(workspace, page, components):
    prefix = "all_websites/" + workspace.slug + "/"
    files = {prefix + name: content for name, content in workspace.files(text_only=True).items()}
    files.update({entry["path"]: entry["content"].encode() for entry in components or []})
    roots = [prefix + page["path"], *(prefix + path for path in page.get("additional_paths", []))]
    selected = source_dependency_names(files, roots)
    return [entry for entry in components or [] if entry["path"] in selected]
