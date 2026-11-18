import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile


def verified_pdf(content):
    with TemporaryDirectory(prefix="website-pdf-") as temporary, TemporaryFile() as output:
        source = Path(temporary) / "original.pdf"
        source.write_bytes(content)
        source.chmod(0o600)
        command = [sys.executable, "-m", "app.document_process", "info", str(source)]
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL, timeout=15, umask=0o077)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Original-PDF konnte nicht rechtzeitig geprüft werden") from None
        if result.returncode or output.tell() > 65536:
            raise ValueError("Original-PDF konnte nicht gelesen werden")
        output.seek(0)
        information = output.read().decode("utf-8", errors="replace")
        pages = re.search(r"^Pages:\s+([0-9]+)\s*$", information, re.MULTILINE)
        if not pages or int(pages[1]) < 1 or not re.search(r"^Encrypted:\s+no\s*$", information, re.MULTILINE):
            raise ValueError("Original-PDF ist leer oder verschlüsselt")
    return ".pdf", "application/pdf", content
