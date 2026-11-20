import math

from app.panorama_proof_contract import expected_panorama_images
from app.source_function_tours import source_function_tours


def fixture_horizontal_fov(phase):
    fov = 30 if phase == "zoom-min" else 120 if phase == "zoom-max" else 60
    return math.degrees(2 * math.atan(1.6 * math.tan(math.radians(fov) / 2)))


def panorama_function_fixture():
    url = "https://own-source.example.invalid/scene.xml"
    scene = {
        "url": url,
        "camera": {
            "start": {"pan": 0, "tilt": 0, "fov": 60},
            "min": {"pan": -180, "tilt": -90, "fov": 30},
            "max": {"pan": 180, "tilt": 90, "fov": 120},
        },
        "fov_mode": 0,
        "control": {},
        "autorotate": {},
        "faces": ["https://own-source.example.invalid/face-" + str(index) for index in range(6)],
        "hotspots": [],
        "face_size": 100,
        "tile_scale": 1.1,
        "unsupported_nodes": [],
    }
    tour = {"initial": url, "scenes": [scene], "navigation": [], "skin_images": []}
    page = {"path": "index.html", "source_page": 0, "capabilities": [{"id": "p0:panorama0", "kind": "PANORAMA", "source": tour}]}
    case = {
        "id": "original-tour",
        "path": "index.html",
        "description": "Original room and genuine rendering",
        "steps": [
            {"kind": "visible", "selector": "#tour", "value": "", "attribute": ""},
            {"kind": "tour", "selector": "#tour", "value": "p0:panorama0", "attribute": ""},
            {"kind": "attribute", "selector": "#tour", "value": "true", "attribute": "data-panorama-ready"},
        ],
    }
    plan = {
        "cases": [case],
        "capabilities": [{"id": "p0:panorama0", "status": "CASES_REQUIRED", "reason": "Full original adapter", "case_ids": [case["id"]]}],
    }
    review = {"media_library": [{"url": url, "quality": "ORIGINAL_PROJECTION", "sha256": "a" * 64} for url in scene["faces"]]}
    contract = source_function_tours(review, plan, page)[0]
    value = {
        **{key: contract[key] for key in ["id", "case_id", "source_sha256", "contract_sha256"]},
        "scenes": [url],
        "transitions": [],
        "controls": {
            "0:pointer": "PASSED",
            "0:keyboard": "PASSED",
            "0:wheel": "PASSED",
            "0:minimum": "30",
            "0:maximum": "120",
            "fullscreen": "PASSED",
        },
        "navigation": [],
        "information": "NOT_REQUIRED",
        "provenance": "NOT_REQUIRED",
        "images": [
            {
                "scene": scene,
                "phase": phase,
                "pose": {"yaw": 0, "pitch": 0, "hfov": fixture_horizontal_fov(phase)},
                "file": "a" * 32 + "-1440-" + str(index).zfill(3) + ".jpg",
                "sha256": "b" * 64,
                "bytes": 123,
            }
            for index, (scene, phase) in enumerate(expected_panorama_images(contract))
        ],
    }
    return review, plan, page, contract, value
