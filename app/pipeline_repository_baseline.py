def repository_baseline_matches(progress, repository, workspace):
    expected = progress.state.get("expected_repository_tree") or progress.state.get("repository_source_tree")
    current = repository.git("rev-parse", f"HEAD:all_websites/{repository.slug}") if repository.site.is_dir() else None
    if expected is not None:
        return expected == current
    return progress.state.get("base_fingerprint") in {None, workspace.fingerprint()}


def remember_repository_baseline(progress, repository):
    current = repository.git("rev-parse", f"HEAD:all_websites/{repository.slug}") if repository.site.is_dir() else None
    progress.save(progress.state["stage"], repository_source_tree=current, expected_repository_tree=current)
