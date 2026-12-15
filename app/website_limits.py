from pathlib import PurePosixPath

maximum_website_files = 4096
maximum_website_text_bytes = 8 * 1024 * 1024
maximum_website_bytes = 256 * 1024 * 1024
maximum_website_file_bytes = 20 * 1024 * 1024

image_file_extensions = {".avif", ".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".svgz", ".webp"}


def website_budget_bytes(name, size):
    return 0 if PurePosixPath(name).suffix.lower() in image_file_extensions else size


def website_inventory_bytes(inventory):
    return sum(website_budget_bytes(name, size) for name, size in inventory.items())
