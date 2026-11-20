from app.panorama_detail_evidence import validate_panorama_details
from app.panorama_detail_regions import panorama_detail_boxes, panorama_detail_outline
from app.source_function_inventory import inventory_digest


def panorama_restoration_coordinates(record, original):
    if "detail_restoration" not in record.assessment:
        return None
    validate_panorama_details(record, original)
    receipt = record.assessment["detail_restoration"]
    size = receipt["size"]
    boxes = panorama_detail_boxes({"regions": receipt["regions"]}, size)
    return {
        "policy": 1,
        "space": "SELECTED_ORIGINAL_FACE_BEFORE_PROJECTION",
        "coordinate_system": "NORMALIZED_IMAGE_0_10000",
        "normalization_extent": 10000,
        "horizontal_axis": "x_pixels = x_normalized * image_width / 10000",
        "vertical_axis": "y_pixels = y_normalized * image_height / 10000",
        "size": size,
        "original_sha256": receipt["source_sha256"],
        "selected_sha256": record.sha256,
        "restoration_receipt_sha256": inventory_digest(receipt),
        "regions": [
            {
                "subject": region["subject"],
                "normalized_bounds": [region[key] for key in ["left", "top", "right", "bottom"]],
                "pixel_bounds": [region[key] * side / 10000 for key, side in zip(["left", "top", "right", "bottom"], size * 2, strict=True)],
                "normalized_outline": region["outline"],
                "pixel_outline": [list(point) for point in panorama_detail_outline(region, size)],
                "actual_patch_box": list(box),
            }
            for region, box in zip(receipt["regions"], boxes, strict=True)
        ],
    }
