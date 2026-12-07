import base64
import gzip
import json
import os
import signal
import subprocess
from contextlib import suppress
from pathlib import Path

from app.build_artifact_files import write_artifact_file
from app.job_process import wait_job_process


def original_media_view(original, directory):
    if original.suffix not in {".svg", ".svgz"}:
        return original
    target = directory / "original-vorschau.png"
    if target.is_file() and not target.is_symlink():
        return target
    content = original.read_bytes()
    if content.startswith(b"\x1f\x8b"):
        content = gzip.decompress(content)
    root = Path(__file__).parent.parent
    program = (
        "import {chromium} from " + json.dumps((root / "node_modules/playwright/index.mjs").as_uri()) + ";\n"
        "import {browserLaunchOptions} from " + json.dumps((root / "browser/launch.js").as_uri()) + ";\n"
        "let input='';for await(const chunk of process.stdin)input+=chunk;\n"
        "const browser=await chromium.launch(browserLaunchOptions(true));\n"
        "try{const context=await browser.newContext({viewport:{width:1600,height:1600}});\n"
        "await context.route('**/*',route=>route.abort());const page=await context.newPage();\n"
        "await page.setContent('<style>body{margin:0}img{display:block;max-width:1600px;max-height:1600px}</style>');\n"
        "await page.evaluate(value=>{const image=document.createElement('img');image.src='data:image/svg+xml;base64,'+value;"
        "document.body.append(image);return image.decode();},input);\n"
        "process.stdout.write((await page.locator('img').screenshot({type:'png',omitBackground:true})).toString('base64'));\n"
        "}finally{await browser.close();}\n"
    )
    process = subprocess.Popen(
        ["node", "--input-type=module", "-e", program], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True
    )
    try:
        output, diagnostics = wait_job_process(process, 45, base64.b64encode(content))
    except BaseException:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=10)
        raise
    if process.returncode:
        raise ValueError("SVG-Betrachtung fehlgeschlagen: " + diagnostics.decode(errors="replace")[-2000:])
    write_artifact_file(target, base64.b64decode(output, validate=True))
    return target
