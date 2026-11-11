import hashlib
import json
import subprocess
from pathlib import Path


def encode_explainer(source):
    code = """
import json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(prefix='website-explainer-') as temporary:
 source=Path(temporary)/'source.webm'
 target=Path(temporary)/'explainer.mp4'
 source.write_bytes(sys.stdin.buffer.read())
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(source),'-an','-c:v','libx264','-preset','fast','-crf','22',
  '-threads','1','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],check=True)
 details=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
  'format=duration:stream=codec_name,pix_fmt,width,height','-of','json',str(target)]))
 assert target.stat().st_size<10*1024*1024
 print(json.dumps(details),file=sys.stderr)
 sys.stdout.buffer.write(target.read_bytes())
"""
    arguments = ["docker", "compose", "-f", "compose.dev.yml", "exec", "-T", "flask", "python", "-c", code]
    result = subprocess.run(arguments, input=source.read_bytes(), capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError("Erklärvideo konnte nicht kodiert werden: " + result.stderr.decode()[-2000:])
    metadata = json.loads(result.stderr)
    stream = metadata["streams"][0]
    assert 47 <= float(metadata["format"]["duration"]) <= 51
    assert (stream["codec_name"], stream["pix_fmt"], stream["width"], stream["height"]) == ("h264", "yuv420p", 1280, 720)
    destination = Path("app/static/public/website-explainer.mp4")
    destination.write_bytes(result.stdout)
    proof = {"status": "PASSED", "metadata": metadata, "bytes": len(result.stdout), "sha256": hashlib.sha256(result.stdout).hexdigest()}
    Path(".local/agent-manual/goal-explainer-video.json").write_text(json.dumps(proof, indent=2))
    print(json.dumps(proof))
