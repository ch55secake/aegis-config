"""Local diagnostics and bounded monitoring recovery on Aegis and Rake."""

import fcntl
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


DARWIN = sys.platform == "darwin"
LAUNCHD = {
    "stardust": "com.ch55secake.stardust",
    "node_exporter": "org.nixos.prometheus-node-exporter",
}
LINUX_RESTART = {
    "stardust": ["/usr/bin/systemctl", "restart", "stardust.service"],
    "node_exporter": [
        "/usr/bin/docker", "--host=unix:///var/run/docker.sock",
        "restart", "--timeout", "5", "node_exporter",
    ],
    "process_exporter": ["/usr/bin/systemctl", "restart", "prometheus-process-exporter.service"],
}
SERVICES = LAUNCHD if DARWIN else LINUX_RESTART
RUN_DIR = Path("/private/var/run" if DARWIN else "/run")
COOLDOWN = 600


def healthy(service):
    if service == "stardust":
        port, path = (28787 if DARWIN else 8787), "/api/v1/health"
    else:
        port, path = {"node_exporter": 9100, "process_exporter": 9256}[service], "/metrics"
    client = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        client.request("GET", path)
        response = client.getresponse()
        if response.status != 200:
            return False
        body = response.read(1 << 20)
        if service == "stardust":
            return json.loads(body).get("status") == "ok"
        return f"{service}_build_info{{".encode() in body
    except (OSError, HTTPException, ValueError, AttributeError):
        return False
    finally:
        client.close()


def status(service):
    if not DARWIN:
        # The SSH account can probe the exporter without Docker socket access.
        return {"healthy": healthy(service)}
    result = subprocess.run(
        ["/bin/launchctl", "print", f"system/{LAUNCHD[service]}"], capture_output=True, text=True, timeout=5
    )
    # launchctl's full output can include environment variables.
    fields = re.findall(r"^\t(state|pid|runs|last exit code) = (.+)$", result.stdout, re.MULTILINE)
    return {"healthy": healthy(service), **dict(fields)}


def host_status():
    disk = shutil.disk_usage("/System/Volumes/Data" if DARWIN else "/")
    # Executable names only: command arguments can contain credentials.
    rows = subprocess.run(
        ["/bin/ps", "-Ac" if DARWIN else "-A", "-o", "pid=,ppid=,pcpu=,rss=,comm="],
        capture_output=True, text=True, check=True, timeout=5,
    ).stdout
    processes = []
    # Short-lived probes can dominate Linux ps's lifetime CPU percentages.
    probe = str(os.getpid())
    for row in rows.splitlines():
        pid, ppid, cpu, rss, name = row.split(maxsplit=4)
        if probe in (pid, ppid):
            continue
        processes.append({"name": name, "cpu_pct": float(cpu), "rss_mib": int(rss) // 1024})
    return {
        "total_gib": round(disk.total / 2**30, 2),
        "free_gib": round(disk.free / 2**30, 2),
        "load_1m_5m_15m": [round(x, 2) for x in os.getloadavg()],
        "top_cpu": sorted(processes, key=lambda p: -p["cpu_pct"])[:5],
        "top_memory": sorted(processes, key=lambda p: -p["rss_mib"])[:5],
        "services": {name: status(name) for name in SERVICES},
    }


def recover(service):
    if DARWIN:
        label = LAUNCHD[service]
        command = ["/bin/launchctl", "kickstart", "-k", f"system/{label}"]
    else:
        label = service
        command = LINUX_RESTART[service]
    if healthy(service):
        return {"action": "skipped: healthy", "healthy": True}
    # The root-owned stamp doubles as a lock across concurrent alert threads.
    path = RUN_DIR / f"hermes-{label}"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW_ANY", os.O_NOFOLLOW), 0o600)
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
                command, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
                stdin=subprocess.DEVNULL, capture_output=True, timeout=12,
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
        print(json.dumps(host_status()))
    elif len(sys.argv) == 2 and sys.argv[1] in SERVICES:
        print(json.dumps(recover(sys.argv[1])))
    else:
        sys.exit("Unknown monitoring service")
