import json
import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import ProxyHandler, build_opener


def main():
    with build_opener(ProxyHandler({})).open("http://127.0.0.1:5000/api/health", timeout=3) as response:
        if response.status != 200:
            raise ValueError("Lokales Backend ist nicht bereit")
    if os.environ.get("LOCAL_BROWSER_RUNNER") != "true":
        return
    path = Path(os.environ["MOCK_BROWSER_RESPONSES"]) / ".ready"
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        expected = int(os.environ["MOCK_BROWSER_UID"])
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != expected or attributes.st_mode & 0o027:
            raise ValueError("Lokaler Browser besitzt keinen eigenen geschützten Bereitschaftsbeleg")
        if not 0 < attributes.st_size <= 1024:
            raise ValueError("Lokaler Browser besitzt keinen begrenzten Bereitschaftsbeleg")
        ready = json.loads(source.read(1025))
    elapsed = (datetime.now(UTC) - datetime.fromisoformat(ready["at"])).total_seconds()
    if ready.get("protocol") != 1 or ready.get("uid") != expected or not -5 <= elapsed <= 15:
        raise ValueError("Lokaler Browser ist nicht bereit oder sein Heartbeat ist veraltet")


if __name__ == "__main__":
    main()
