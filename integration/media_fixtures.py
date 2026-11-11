import subprocess
from io import BytesIO

from PIL import Image
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def pdf_bytes(pages=1, text="Own isolated PDF", encrypted=False, scan=False, lines=1):
    output = BytesIO()
    encryption = StandardEncryption("Own-Test-Password", canPrint=0) if encrypted else None
    canvas = Canvas(output, pagesize=(600, 800) if lines > 1 else (160, 160), encrypt=encryption, invariant=1)
    for index in range(pages):
        if scan:
            canvas.drawImage(ImageReader(Image.new("RGB", (32, 32), (20, 80, 180))), 10, 10, width=120, height=120)
        else:
            for line in range(lines):
                canvas.drawString(5, (780 if lines > 1 else 140) - line * 12, text + " " + str(index + 1))
        canvas.showPage()
    canvas.save()
    return output.getvalue()


def video_file(directory, extension, size="32x32", audio=False):
    destination = directory / ("own." + extension)
    source = "sine=frequency=440:sample_rate=8000" if audio else "testsrc=size=" + size + ":rate=1"
    codec = "aac" if audio else "libvpx" if extension == "webm" else "libx264"
    command = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", source, "-t", "0.1", "-threads", "1"]
    command += ["-c:a" if audio else "-c:v", codec, str(destination)]
    subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    return destination
