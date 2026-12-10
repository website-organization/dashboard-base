import gzip
import warnings
from io import BytesIO

from PIL import Image

from app.media_pdf import verified_pdf
from app.media_svg import svg_content

formats = {
    "PNG": (".png", "image/png"),
    "JPEG": (".jpg", "image/jpeg"),
    "MPO": (".jpg", "image/jpeg"),
    "WEBP": (".webp", "image/webp"),
    "GIF": (".gif", "image/gif"),
    "ICO": (".ico", "image/x-icon"),
    "AVIF": (".avif", "image/avif"),
}


def verified_image(content):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format not in formats or image.width * image.height > 40000000:
                    raise ValueError("Bildformat oder Bildabmessungen sind nicht erlaubt")
                extension, mime = formats[image.format]
                image.verify()
            with Image.open(BytesIO(content)) as image:
                image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError("Bildabmessungen überschreiten die unterstützte Grenze") from None
    return extension, mime, content


def verified_media(content_type, content):
    if not content or len(content) > 20 * 1024 * 1024:
        raise ValueError("Medienquelle ist leer oder zu groß")
    content_type = content_type.split(";", 1)[0].strip().lower()
    if content.startswith(b"%PDF-"):
        return verified_pdf(content)
    if content.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=BytesIO(content)) as source:
            content = source.read(2 * 1024 * 1024 + 1)
        if len(content) > 2 * 1024 * 1024:
            raise ValueError("Entpackte SVG-Quelle ist zu groß")
        return ".svgz", "image/svg+xml", svg_content(content)
    if content_type == "image/svg+xml" or content.lstrip().startswith((b"<", b"\xef\xbb\xbf<")):
        return ".svgz", "image/svg+xml", svg_content(content)
    if content.startswith(b"wOF2") and len(content) >= 48 and int.from_bytes(content[8:12], "big") == len(content):
        return ".woff2", "font/woff2", content
    video_brands = {b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"avc1", b"mp41", b"mp42", b"M4V ", b"dash"}
    if len(content) >= 16 and content[4:8] == b"ftyp" and content[8:12] in video_brands:
        return ".mp4", "video/mp4", content
    if content.startswith(b"\x1aE\xdf\xa3") and b"webm" in content[:4096] and content_type in {"video/webm", "audio/webm"}:
        return ".webm", content_type, content
    if content.startswith(b"OggS") and content_type in {"audio/ogg", "application/ogg", "video/ogg"}:
        return ".ogg", content_type, content
    if content.startswith(b"RIFF") and content[8:12] == b"WAVE" and content_type in {"audio/wav", "audio/x-wav"}:
        return ".wav", "audio/wav", content
    if (content.startswith(b"ID3") or content[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"}) and content_type == "audio/mpeg":
        return ".mp3", "audio/mpeg", content
    return verified_image(content)
