import os
import re
import time
from io import BytesIO
from pathlib import Path

from flask import current_app
from PIL import Image

from app.agent_errors import CodexExecutionError
from app.image_comparison import compare_restoration
from app.image_quality_cli import image_quality_call
from app.image_quality_protocol import restoration_schema
from app.media_formats import verified_image
from app.media_process import MediaUnavailable
from app.restoration_canvas import restored_canvas


class RestorationGeometryError(CodexExecutionError):
    pass


def restored_image(value, generated_root, started, original_size, portrait=False, original=None):
    if not isinstance(value, dict) or set(value) != {"image_path", "image_generated"} or type(value["image_generated"]) is not bool:
        raise CodexExecutionError("Unvollständige Bildrestaurierung")
    if value["image_generated"] is False and value["image_path"] is None:
        return None
    name = value["image_path"]
    if not value["image_generated"] or not isinstance(name, str) or len(name) > 4096:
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
    aspect_valid = 0.65 <= width / height <= 1.05 if portrait else 0.88 <= ratio_change <= 1.12
    if not portrait and not aspect_valid and (normalized := restored_canvas(original, content)):
        content = normalized
        with Image.open(BytesIO(content)) as image:
            width, height = image.size
        aspect_valid = 0.88 <= width / height / (previous_width / previous_height) <= 1.12
    if extension != ".png" or max(width, height) < max(1024, max(original_size) * 0.95) or not aspect_valid:
        raise RestorationGeometryError("Bildrestaurierung verändert Format oder Seitenverhältnis unzulässig")
    return content


def restore_source_image(content, size, portrait=False):
    prompt = (
        "Call image_gen__imagegen directly exactly once using num_last_images_to_include=1 to restore the attached public source image. "
        "It is already visible: do not use view_image, filesystem references, shell, apps, web search or any other tool. "
        "Produce a sharp high-resolution restoration, preserving the same person, facial identity, expression, pose, composition, colors, "
        "all exact text, logos, names, digits and product details. Do not invent details, medical facts, measurements or lettering. "
        "Preserve tiny embroidery, lettering and logos at their ORIGINAL level of legibility: unresolved stitch-like marks must remain "
        "unresolved marks, even if you recognize or can guess a brand. Never turn them into new readable words or change any logo. "
        "Concentrate restoration on the face, photographic edges and natural textures; do not redesign clothing or its motifs. "
        "Keep the original aspect ratio and transparent areas. Do not generate website code. "
        "Return the tool's actual local PNG output path and image_generated true if the image tool produced an image. "
        "A separate visual audit will compare the actual original and output files; do not guess an audit result yourself. "
        "Return no data URL, base64 or invented path. Return null and false only if the image tool actually failed to produce an image."
    )
    if portrait:
        prompt += (
            " This is a single-person portrait: produce a tight photographic head-and-shoulders crop in portrait orientation. "
            "Keep the complete head, hair, ears, glasses, facial shape, expression, neck and upper collar with the original background. "
            "Crop below the collar BEFORE any shirt emblems, embroidery, brand lettering or chest motifs enter the frame. "
            "Do not include, recreate, replace or invent those excluded details. Do not change the person's identity, age or pose. "
            "This explicit portrait crop takes precedence over preserving the full-body composition and original aspect ratio."
        )
    authentication = current_app.config.get("CODEX_HOME") or Path.home() / ".codex"
    feedback = ""
    for _ in range(2):
        started = time.time()
        request = prompt + f" Original dimensions: {size[0]} by {size[1]} pixels. Do not add blank canvas margins. " + feedback
        value = image_quality_call([content], request, restoration_schema, generate=True)
        try:
            candidate = restored_image(value, Path(authentication) / "generated_images", started, size, portrait=portrait, original=content)
        except RestorationGeometryError:
            feedback = " The preceding output had invalid dimensions or aspect ratio. Keep the original framing without added borders."
            continue
        accepted = candidate is not None and compare_restoration(content, candidate, portrait=portrait)
        if accepted:
            return candidate
        feedback = " The preceding candidate failed independent visual verification; preserve original identity and facts more faithfully."
    raise MediaUnavailable("Keine unabhängig bestätigte scharfe Bildrestaurierung verfügbar")
