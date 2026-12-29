"""Local stdio MCP tools for the Aegis gateway."""

import json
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
    return json.loads(run(monitor_helper, "status"))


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
