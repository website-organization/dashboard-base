import math

from PIL import Image, ImageChops, ImageFilter, ImageStat

from app.panorama_reference import panorama_reference

panorama_comparison_policy = 1


def compare_panorama_image(actual, original_faces, pose, scale):
    if actual.mode != "RGB" or not 64 <= actual.width <= 4096 or not 64 <= actual.height <= 4096:
        raise ValueError("Panorama-Bildnachweis besitzt keine begrenzte echte RGB-Messfläche")
    size = (160, round(actual.height * 160 / actual.width))
    expected = panorama_reference(original_faces, pose, size, scale)
    visible = actual.resize(size, Image.Resampling.LANCZOS)
    difference = ImageChops.difference(visible.filter(ImageFilter.GaussianBlur(1)), expected.filter(ImageFilter.GaussianBlur(1)))
    error = sum(value * value for value in ImageStat.Stat(difference).rms) / 3
    psnr = 99 if error == 0 else 10 * math.log10(255 * 255 / error)
    return {"policy": panorama_comparison_policy, "status": "PASSED" if psnr >= 28 else "FAILED", "psnr": round(psnr, 3), "width": 160}
