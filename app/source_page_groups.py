def captured_goal_groups(goals):
    groups = {}
    for key, goal in goals.items():
        pages = goal.get("state", {}).get("source", {}).get("pages", [])
        if pages:
            groups.setdefault(pages[0]["url"], []).append((key, goal))
    return list(groups.values())


def canonical_goal_owner(goals, key):
    for group in captured_goal_groups(goals):
        if any(identifier == key for identifier, _ in group):
            return group[0] if group[0][0] != key else None
    return None
