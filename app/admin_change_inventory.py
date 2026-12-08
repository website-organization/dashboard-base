from pathlib import PurePosixPath

from PIL import Image


def change_media_inventory(workspace):
    result = []
    raster = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".ico"}
    for name, size in workspace.inventory().items():
        entry = {"path": name, "bytes": size}
        suffix = PurePosixPath(name).suffix.lower()
        if suffix in raster:
            try:
                with Image.open(workspace.site / name) as image:
                    entry.update(width=image.width, height=image.height, format=image.format)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                entry.update(width=None, height=None, image_metadata_error=str(error))
        elif suffix in {".svg", ".svgz"}:
            entry.update(width=None, height=None, format="SVG")
        result.append(entry)
    return result
