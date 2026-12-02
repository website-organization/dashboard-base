import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    request_path = Path(sys.argv[0] + ".json")
    request = json.loads(request_path.read_text())
    process = subprocess.run(request["command"], capture_output=True, text=True, errors="replace", check=False)
    result = {
        "tool": request["tool"],
        "status": "PASSED" if process.returncode == 0 else "FAILED",
        "results": [{"command": request["command"], "returncode": process.returncode, "stdout": process.stdout, "stderr": process.stderr}],
    }
    descriptor = os.open(str(request_path) + ".result", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump(result, stream, ensure_ascii=False)


if __name__ == "__main__":
    main()
