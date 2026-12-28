"""Local stdio MCP tools for the Aegis gateway."""

import json
import os
import shutil
import subprocess
import sys
from typing import Literal

from mcp.server.mcpserver import MCPServer


server = MCPServer("aegis")
cache_helper, monitor_helper = sys.argv[1:]


def run(*args):
    return subprocess.run(
        args, cwd="/", env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=45,
    ).stdout


def helper(user, program, action):
    try:
        return json.loads(run("/usr/bin/sudo", "-n", "-u", user, program, action))
    except (subprocess.SubprocessError, ValueError):
        return {"error": "Helper failed or timed out. Check the installed sudo policy and host status."}


@server.tool()
def host_status() -> dict:
    """Inspect Aegis disk space, load, busy processes and local monitoring service health."""
    disk = shutil.disk_usage("/System/Volumes/Data")
    # Executable names only: command arguments can contain credentials.
    processes = []
    for row in run("/bin/ps", "-Ac", "-o", "pcpu=,rss=,comm=").splitlines():
        cpu, rss, name = row.split(maxsplit=2)
        processes.append({"name": name, "cpu_pct": float(cpu), "rss_mib": int(rss) // 1024})
    return {
        "total_gib": round(disk.total / 2**30, 2),
        "free_gib": round(disk.free / 2**30, 2),
        "load_1m_5m_15m": [round(x, 2) for x in os.getloadavg()],
        "top_cpu": sorted(processes, key=lambda p: -p["cpu_pct"])[:5],
        "top_memory": sorted(processes, key=lambda p: -p["rss_mib"])[:5],
        "services": json.loads(run(monitor_helper, "status")),
    }


@server.tool()
def build_cache_status() -> dict:
    """Measure idle Rust incremental caches eligible for cleanup on Aegis without deleting them."""
    return helper("oscar", cache_helper, "status")


@server.tool()
def clean_build_cache() -> dict:
    """Below 40 GiB free, trim idle Nova Rust incremental caches toward 48 GiB free on Aegis."""
    return helper("oscar", cache_helper, "clean")


@server.tool()
def recover_monitor(service: Literal["stardust", "node_exporter"]) -> dict:
    """Restart one unhealthy Aegis monitoring service after repeated failed probes and recheck it."""
    return helper("root", monitor_helper, service)


if __name__ == "__main__":
    server.run()
