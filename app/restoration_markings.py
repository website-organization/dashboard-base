import hashlib
from io import BytesIO
from types import SimpleNamespace

from app.image_comparison import compare_restoration, comparison_fields
from app.image_quality_cli import image_quality_call
from app.image_quality_prompt import original_image_quality_prompt
from app.image_quality_protocol import quality_result, quality_schema
from app.media_process import MediaUnavailable
from app.restoration_marking_evidence import validate_marking_preservation
from app.restoration_marking_pixels import opaque_marking_image, original_marking_patch
from app.restoration_marking_protocol import marking_prompt, marking_regions, marking_schema, photographic_marking_prompt


def preserve_original_markings(original, candidate, portrait=True):
    source, output = opaque_marking_image(original), opaque_marking_image(candidate)
    value = image_quality_call([original, candidate], marking_prompt if portrait else photographic_marking_prompt, marking_schema)
    boxes = marking_regions(value, source.size, output.size)
    if not boxes:
        return None
    for original_box, candidate_box in boxes:
        patch, mask = original_marking_patch(source, original_box, candidate_box)
        output.paste(patch, candidate_box, mask)
    stream = BytesIO()
    output.save(stream, format="PNG")
    content = stream.getvalue()
    if not compare_restoration(original, content, portrait=portrait):
        raise MediaUnavailable("Erhaltene Originalmarkierungen besitzen keinen bestandenen vollständigen Bildvergleich")
    digest = hashlib.sha256(content).hexdigest()
    metadata = [{"source_sha256": digest, "width": output.width, "height": output.height}]
    quality = quality_result(
        image_quality_call([content], original_image_quality_prompt(metadata, candidate=True), quality_schema([digest])), [digest]
    )[0]
    receipt = {
        "policy": 1,
        "source_content_sha256": hashlib.sha256(original).hexdigest(),
        "generated_sha256": hashlib.sha256(candidate).hexdigest(),
        "output_pixels_sha256": hashlib.sha256(output.tobytes()).hexdigest(),
        "original_size": list(source.size),
        "size": list(output.size),
        "regions": value["regions"],
        "fidelity": dict.fromkeys(comparison_fields, True),
        "quality": quality,
    }
    assessment = {"decision": "RESTORE", "kind": "PORTRAIT" if portrait else "PHOTO", "preservation": receipt}
    validate_marking_preservation(SimpleNamespace(assessment=assessment, content=content, sha256=digest), original)
    return content, receipt
