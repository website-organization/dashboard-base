import os
import re
import time
from io import BytesIO
from pathlib import Path

from flask import current_app
from PIL import Image

from app.agent_errors import CodexExecutionError
from app.image_quality_cli import image_quality_call
from app.image_quality_protocol import restoration_schema
from app.media_formats import verified_image


def restored_image(value, generated_root, started, original_size):
    if not isinstance(value, dict) or set(value) != {"image_path", "invariants_preserved"} or type(value["invariants_preserved"]) is not bool:
        raise CodexExecutionError("Unvollständige Bildrestaurierung")
    if value["invariants_preserved"] is False and value["image_path"] is None:
        return None
    name = value["image_path"]
    if not value["invariants_preserved"] or not isinstance(name, str) or len(name) > 4096:
        raise CodexExecutionError("Bildrestaurierung erhält die Originalmerkmale nicht")
    path, root = Path(name), Path(generated_root)
    try:
        relative = path.relative_to(root)
    except ValueError:
        raise CodexExecutionError("Bildrestaurierung liegt außerhalb ihres Ausgabeverzeichnisses") from None
    if len(relative.parts) != 2 or not re.fullmatch(r"[0-9a-f-]{36}/exec-[0-9a-f-]{36}\.png", relative.as_posix()):
        raise CodexExecutionError("Bildrestaurierung benötigt eine konkrete eigene PNG-Datei")
    if any(candidate.is_symlink() for candidate in [root, path.parent, path]) or not path.is_file():
        raise CodexExecutionError("Bildrestaurierung enthält unzulässige Dateiverweise")
    metadata = path.stat()
    if metadata.st_uid != os.geteuid() or metadata.st_mtime < started - 2 or not 0 < metadata.st_size <= 20 * 1024 * 1024:
        raise CodexExecutionError("Bildrestaurierung ist nicht neu, eigenständig und begrenzt")
    content = path.read_bytes()
    extension, _, _ = verified_image(content)
    with Image.open(BytesIO(content)) as image:
        width, height = image.size
    previous_width, previous_height = original_size
    ratio_change = width / height / (previous_width / previous_height)
    if extension != ".png" or max(width, height) < max(1024, max(original_size) * 0.95) or not 0.88 <= ratio_change <= 1.12:
        raise CodexExecutionError("Bildrestaurierung verändert Format oder Seitenverhältnis unzulässig")
    return content


def restore_source_image(content, size):
    prompt = (
        "Call image_gen__imagegen directly exactly once using num_last_images_to_include=1 to restore the attached public source image. "
        "It is already visible: do not use view_image, filesystem references, shell, apps, web search or any other tool. "
        "Produce a sharp high-resolution restoration, preserving the same person, facial identity, expression, pose, composition, colors, "
        "all exact text, logos, names, digits and product details. Do not invent details, medical facts, measurements or lettering. "
        "Keep the original aspect ratio and transparent areas. Do not generate website code. "
        "After the image tool returns, compare the visible original and generated image. If any identity, text or factual detail changed, "
        "return image_path null and invariants_preserved false. Otherwise return the tool's actual local PNG output path and true. "
        "Return no data URL, base64 or invented path. If an accurate restoration is impossible, return null and false."
    )
    started = time.time()
    value = image_quality_call([content], prompt, restoration_schema, generate=True)
    authentication = current_app.config.get("CODEX_HOME") or Path.home() / ".codex"
    return restored_image(value, Path(authentication) / "generated_images", started, size)
