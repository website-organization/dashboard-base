import math
import re


def interaction_numbers(value, count, minimum, maximum):
    parts = value.split(",")
    pattern = r"-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,6})?"
    if len(parts) != count or any(not re.fullmatch(pattern, part.strip()) for part in parts):
        raise ValueError("Browser-Interaktion benötigt ausdrücklich begrenzte Zahlenwerte")
    numbers = [float(part) for part in parts]
    if any(not math.isfinite(number) or not minimum <= number <= maximum for number in numbers):
        raise ValueError("Browser-Interaktion überschreitet ihren erlaubten Wertebereich")
    return numbers


def validate_numeric_interaction(kind, value):
    if kind == "drag":
        start_x, start_y, end_x, end_y = interaction_numbers(value, 4, 1, 99)
        if math.hypot(end_x - start_x, end_y - start_y) < 5:
            raise ValueError("Browser-Ziehbewegung benötigt eine tatsächliche begrenzte Bewegung")
    elif kind == "wheel":
        if not re.fullmatch(r"-?[1-9][0-9]{0,2}", value) or not -600 <= int(value) <= 600:
            raise ValueError("Browser-Mausrad benötigt eine begrenzte Richtung und Schrittweite")
    elif kind == "range":
        minimum, maximum = interaction_numbers(value, 2, -999999999, 999999999)
        if minimum > maximum:
            raise ValueError("Browser-Zahlenbereich benötigt geordnete Grenzen")
    elif kind == "resize":
        width, height = interaction_numbers(value, 2, 320, 1920)
        if width != int(width) or height != int(height) or height > 1440:
            raise ValueError("Browser-Ansichtsgröße benötigt begrenzte ganze Pixelmaße")
    elif kind == "size":
        minimum_width, maximum_width, minimum_height, maximum_height = interaction_numbers(value, 4, 1, 4096)
        if minimum_width > maximum_width or minimum_height > maximum_height:
            raise ValueError("Browser-Elementgröße benötigt geordnete Pixelgrenzen")
