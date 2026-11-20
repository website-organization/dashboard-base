import math

from PIL import Image


def cube_direction(vector):
    x, y, z = vector
    major = max(abs(x), abs(y), abs(z))
    if abs(z) == major:
        return (0, x / major, -y / major) if z >= 0 else (2, -x / major, -y / major)
    if abs(x) == major:
        return (1, -z / major, -y / major) if x >= 0 else (3, z / major, -y / major)
    return (4, x / major, z / major) if y >= 0 else (5, x / major, -z / major)


def panorama_reference(faces, pose, size, scale):
    if not isinstance(pose, dict) or set(pose) != {"yaw", "pitch", "hfov"}:
        raise ValueError("Panorama-Referenz benötigt die vollständige gebundene Kameraposition")
    if any(type(value) not in {int, float} or not math.isfinite(value) for value in [*pose.values(), scale]):
        raise ValueError("Panorama-Referenz benötigt endliche Kamera- und Geometriewerte")
    yaw, pitch, hfov = (pose[key] for key in ["yaw", "pitch", "hfov"])
    if not (-180 <= yaw <= 180 and -90 <= pitch <= 90 and 1 <= hfov < 180 and 1 <= scale <= 2):
        raise ValueError("Panorama-Referenz überschreitet ihre Kameragrenzen")
    if (
        len(size) != 2
        or any(type(value) is not int or value < 1 for value in size)
        or size[0] > 320
        or size[1] > 1024
        or size[0] * size[1] > 320 * 320
    ):
        raise ValueError("Panorama-Referenz benötigt eine begrenzte Messfläche")
    if len(faces) != 6 or any(face.mode != "RGB" or face.width != face.height or not 16 <= face.width <= 4096 for face in faces):
        raise ValueError("Panorama-Referenz benötigt sechs begrenzte originale RGB-Würfelflächen")
    faces = [face.resize((512, 512), Image.Resampling.LANCZOS) for face in faces]
    width, height = size
    image = Image.new("RGB", size)
    output = image.load()
    sine_yaw, cosine_yaw = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sine_pitch, cosine_pitch = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    tangent = math.tan(math.radians(hfov) / 2)
    pixels = [face.load() for face in faces]
    for row in range(height):
        vertical = (1 - (row + 0.5) * 2 / height) * tangent * height / width
        forward = cosine_pitch - vertical * sine_pitch
        upward = vertical * cosine_pitch + sine_pitch
        for column in range(width):
            horizontal = ((column + 0.5) * 2 / width - 1) * tangent
            world = (cosine_yaw * horizontal + sine_yaw * forward, upward, -sine_yaw * horizontal + cosine_yaw * forward)
            index, u, v = cube_direction(world)
            face = faces[index]
            x = min(face.width - 1, max(0, (1 + u / scale) * face.width / 2 - 0.5))
            y = min(face.height - 1, max(0, (1 + v / scale) * face.height / 2 - 0.5))
            left, top = int(x), int(y)
            right, bottom = min(left + 1, face.width - 1), min(top + 1, face.height - 1)
            dx, dy = x - left, y - top
            samples = [pixels[index][left, top], pixels[index][right, top], pixels[index][left, bottom], pixels[index][right, bottom]]
            output[column, row] = tuple(
                round((a * (1 - dx) + b * dx) * (1 - dy) + (c * (1 - dx) + d * dx) * dy) for a, b, c, d in zip(*samples, strict=True)
            )
    return image
