from app.panorama_reference_cache import original_panorama_faces


def original_panorama_reference(customer_id, scene, library, maximum_size=512):
    return original_panorama_faces(customer_id, scene, library, maximum_size), scene["tile_scale"]
