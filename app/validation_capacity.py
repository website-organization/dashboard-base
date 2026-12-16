from pathlib import Path


def validation_capacity():
    limits = []
    for name in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            value = (Path(name)).read_text().strip()
            if value != "max":
                limits.append(int(value))
        except (OSError, ValueError):
            continue
    if not limits:
        return 4
    gibibyte = 1024**3
    return max(1, min(4, (min(limits) - 2 * gibibyte) // gibibyte))
