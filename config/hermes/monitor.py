"""Local health checks and supervised recovery for the two monitoring agents."""

import fcntl
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


SERVICES = {
    "stardust": ("com.ch55secake.stardust", 28787, "/api/v1/health"),
    "node_exporter": ("org.nixos.prometheus-node-exporter", 9100, "/metrics"),
}
RUN_DIR = Path("/private/var/run")
COOLDOWN = 600


def healthy(service):
    _, port, path = SERVICES[service]
    client = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        client.request("GET", path)
        response = client.getresponse()
        if response.status != 200:
            return False
        body = response.read(1 << 20)
        if service == "stardust":
            return json.loads(body).get("status") == "ok"
        return b"node_exporter_build_info{" in body
    except (OSError, HTTPException, ValueError, AttributeError):
        return False
    finally:
        client.close()


def status(service):
    label = SERVICES[service][0]
    result = subprocess.run(
        ["/bin/launchctl", "print", f"system/{label}"], capture_output=True, text=True, timeout=5
    )
    # launchctl's full output can include environment variables.
    fields = re.findall(r"^\t(state|pid|runs|last exit code) = (.+)$", result.stdout, re.MULTILINE)
    return {"healthy": healthy(service), **dict(fields)}


def recover(service):
    label = SERVICES[service][0]
    if healthy(service):
        return {"action": "skipped: healthy", "healthy": True}
    # The root-owned stamp doubles as a lock across concurrent alert threads.
    path = RUN_DIR / f"hermes-{label}"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW_ANY, 0o600)
    with os.fdopen(fd, "wb") as stamp:
        try:
            fcntl.flock(stamp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"action": "skipped: recovery in progress"}
        info = os.fstat(stamp.fileno())
        if info.st_size and time.time() - info.st_mtime < COOLDOWN:
            return {"action": "skipped: restart cooldown", "healthy": False}
        time.sleep(2)
        if healthy(service):
            return {"action": "skipped: recovered unaided", "healthy": True}
        stamp.write(b"1")
        stamp.flush()
        try:
            result = subprocess.run(
                ["/bin/launchctl", "kickstart", "-k", f"system/{label}"],
                capture_output=True, timeout=12,
            )
            action = "restarted" if result.returncode == 0 else "restart failed"
        except subprocess.TimeoutExpired:
            action = "restart timed out"
        for _ in range(3):
            time.sleep(1)
            if healthy(service):
                return {"action": action, "healthy": True}
        return {"action": action, "healthy": False}


if __name__ == "__main__":
    if sys.argv[1:] == ["status"]:
        print(json.dumps({name: status(name) for name in SERVICES}))
    elif len(sys.argv) == 2 and sys.argv[1] in SERVICES:
        print(json.dumps(recover(sys.argv[1])))
    else:
        sys.exit("Unknown monitoring service")
