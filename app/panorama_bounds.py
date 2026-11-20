import math


def original_field_of_view(hfov, mode, width, height):
    scale = 1 if mode == 1 else width / math.hypot(width, height) if mode == 2 else min(width / height, 4 / 3) if mode == 3 else width / height
    return math.degrees(2 * math.atan(math.tan(math.radians(hfov) / 2) / scale))


def panorama_image_bounds(image, scene, width, height):
    pose = image["pose"]
    fov = original_field_of_view(pose["hfov"], scene["fov_mode"], width, height)
    lower, upper = scene["camera"]["min"], scene["camera"]["max"]
    minimum_fov, maximum_fov = original_panorama_fov_limits(scene, width, height)
    vertical_half = math.degrees(math.atan(math.tan(math.radians(pose["hfov"]) / 2) * height / width))
    minimum_pitch = lower["tilt"] + (vertical_half if lower["tilt"] > -90 else 0)
    maximum_pitch = upper["tilt"] - (vertical_half if upper["tilt"] < 90 else 0)
    if not minimum_fov - 0.4 <= fov <= maximum_fov + 0.4 or not minimum_pitch - 0.4 <= pose["pitch"] <= maximum_pitch + 0.4:
        raise ValueError("Rundgangsbild bewahrt die Originalgrenzen für Bildwinkel und Neigung nicht")
    span = upper["pan"] - lower["pan"]
    tangent = math.tan(math.radians(vertical_half))
    remainder = math.inf if pose["pitch"] == 0 else 1 / math.tan(math.radians(abs(pose["pitch"]))) - tangent
    extra = math.degrees(math.atan(tangent / remainder)) * span / 360 if remainder > 0 else 0
    margin = pose["hfov"] / 2 + extra
    if span < 360 and not any(lower["pan"] + margin - 0.4 <= -pose["yaw"] + offset <= upper["pan"] - margin + 0.4 for offset in [-360, 0, 360]):
        raise ValueError("Rundgangsbild überschreitet die ursprüngliche Blickrichtung")
    if image["phase"] == "overview":
        start = scene["camera"]["start"]
        yaw_difference = ((pose["yaw"] + start["pan"] + 180) % 360) - 180
        start_fov = max(minimum_fov, min(maximum_fov, start["fov"]))
        if abs(yaw_difference) > 0.4 or abs(pose["pitch"] - start["tilt"]) > 0.4 or abs(fov - start_fov) > 0.4:
            raise ValueError("Rundgangsbild beginnt nicht mit der ursprünglichen Kameraeinstellung")
    if image["phase"] in {"zoom-min", "zoom-max"}:
        limit = minimum_fov if image["phase"] == "zoom-min" else maximum_fov
        if abs(fov - limit) > 0.4:
            raise ValueError("Tatsächliches Rundgangsbild bewahrt die ursprünglichen Zoomgrenzen nicht")


def original_panorama_fov_limits(scene, width, height):
    mode = scene["fov_mode"]
    factor = 1 if mode == 1 else width / math.hypot(width, height) if mode == 2 else min(width / height, 4 / 3) if mode == 3 else width / height
    lower, upper = scene["camera"]["min"], scene["camera"]["max"]
    horizontal, vertical = upper["pan"] - lower["pan"], upper["tilt"] - lower["tilt"]
    hfov = min(
        2 * math.atan(factor * math.tan(math.radians(upper["fov"]) / 2)),
        math.radians(horizontal) if horizontal < 180 else math.inf,
        2 * math.atan(width / height * math.tan(math.radians(vertical) / 2)) if vertical < 180 else math.inf,
    )
    maximum = math.degrees(2 * math.atan(math.tan(hfov / 2) / factor))
    return min(lower["fov"], maximum), maximum
