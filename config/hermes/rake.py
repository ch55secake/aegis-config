"""Rake MCP tools. The SSH key is restricted to the same operations on Rake."""

from ipaddress import IPv4Address
import json
from pathlib import Path
import subprocess
import sys
from typing import Literal

from mcp.server.mcpserver import MCPServer


server = MCPServer("rake")
identity = Path(sys.argv[1])


def request(action):
    key = identity / "id_ed25519"
    hosts = identity / "known_hosts"
    try:
        # A single pinned address and key, provisioned outside the Nix store.
        address = IPv4Address(hosts.read_text().partition(" ")[0])
        result = subprocess.run(
            [
                "/usr/bin/ssh", "-F", "/dev/null", "-T", f"-oIdentityFile={key}",
                "-oBatchMode=yes", "-oIdentitiesOnly=yes", "-oConnectTimeout=6",
                "-oStrictHostKeyChecking=yes", "-oGlobalKnownHostsFile=/dev/null",
                f"-oUserKnownHostsFile={hosts}", f"hermes-repair@{address}", action,
            ],
            cwd="/", env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, check=True, timeout=50,
        )
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"error": "No verified result from Rake. Check reachability, SSH pairing and repair policy."}


@server.tool()
def host_status() -> dict:
    """Inspect Rake disk space, load, busy processes and monitoring service health."""
    return request("host_status")


@server.tool()
def build_cache_status() -> dict:
    """Measure eligible idle Nova Rust incremental caches on Rake without deleting them."""
    return request("build_cache_status")


@server.tool()
def clean_build_cache() -> dict:
    """Below 40 GiB free, trim idle Nova Rust incremental caches toward 48 GiB free on Rake."""
    return request("clean_build_cache")


@server.tool()
def recover_monitor(service: Literal["stardust", "node_exporter", "process_exporter"]) -> dict:
    """Recover one unhealthy Rake monitor after two failed probes, then recheck health."""
    return request(f"recover_monitor {service}")


if __name__ == "__main__":
    server.run()
