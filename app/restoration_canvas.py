from io import BytesIO

from PIL import Image, ImageChops


def restored_canvas(original, candidate):
    if original is None:
        return None
    with Image.open(BytesIO(original)) as source, Image.open(BytesIO(candidate)) as generated:
        source, generated = source.convert("RGBA"), generated.convert("RGBA")
        if source.getextrema()[3] != (255, 255) or generated.getextrema()[3] != (255, 255):
            return None
        width, height = generated.size
        corners = [generated.getpixel(point) for point in [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]]
        color = corners[0]
        if any(abs(channel - expected) > 8 for pixel in corners for channel, expected in zip(pixel, color, strict=True)):
            return None
        background = Image.new("RGB", generated.size, color[:3])
        difference = ImageChops.difference(generated.convert("RGB"), background)
        channels = [channel.point(lambda value: 255 if value > 8 else 0) for channel in difference.split()]
        bounds = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2]).getbbox()
        if bounds is None:
            return None
        left, top, right, bottom = bounds
        vertical = left == 0 and right == width and 0 < top < bottom < height
        horizontal = top == 0 and bottom == height and 0 < left < right < width
        if not vertical and not horizontal:
            return None
        sw, sh = source.size
        edges = [(0, 0, sw, 1), (0, sh - 1, sw, sh)] if vertical else [(0, 0, 1, sh), (sw - 1, 0, sw, sh)]
        for area in edges:
            edge = source.crop(area).convert("RGB")
            delta = ImageChops.difference(edge, Image.new("RGB", edge.size, color[:3]))
            values = [channel.point(lambda value: 255 if value > 24 else 0) for channel in delta.split()]
            distinct = ImageChops.lighter(ImageChops.lighter(values[0], values[1]), values[2])
            if distinct.histogram()[255] < edge.width * edge.height * 0.25:
                return None
        cropped = generated.crop(bounds)
        if not 0.88 <= cropped.width / cropped.height / (sw / sh) <= 1.12:
            return None
        output = BytesIO()
        cropped.save(output, format="PNG")
        return output.getvalue()
