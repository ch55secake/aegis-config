"""Read Aegis credentials once, outside Hermes's hot-reloaded profile."""

import os
from pathlib import Path
import re
import sys


REQUIRED = {
    "DISCORD_BOT_TOKEN",
    "DISCORD_ALLOWED_USERS",
    "DISCORD_ALLOWED_CHANNELS",
    "GRAFANA_DISCORD_WEBHOOK_ID",
    "GRAFANA_URL",
    "GRAFANA_SERVICE_ACCOUNT_TOKEN",
    "OPENCODE_GO_API_KEY",
}


def credentials(path):
    values = {}
    with path.open() as file:
        if os.fstat(file.fileno()).st_mode & 0o077:
            sys.exit(f"Set permissions on {path} to 0600")
        for number, line in enumerate(file, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, _, value = line.partition("=")
            if key not in REQUIRED or key in values or not value or any(c.isspace() for c in value):
                sys.exit(f"Invalid or duplicate setting in {path} at line {number}")
            values[key] = value
    if missing := REQUIRED - values.keys():
        sys.exit(f"Missing settings in {path}: {', '.join(sorted(missing))}")
    # MCP sends the service account token on the first request, before redirects.
    if not values["GRAFANA_URL"].startswith("https://"):
        sys.exit(f"GRAFANA_URL in {path} must start with https://")

    # With no human allowlist Hermes can grant access to an entire channel.
    for key in ("DISCORD_ALLOWED_USERS", "DISCORD_ALLOWED_CHANNELS", "GRAFANA_DISCORD_WEBHOOK_ID"):
        ids = values[key].split(",") if key == "DISCORD_ALLOWED_USERS" else [values[key]]
        if not all(re.fullmatch(r"[1-9][0-9]{14,19}", uid) and int(uid) < 2**64 for uid in ids):
            sys.exit(f"Invalid Discord ID in {key}")
    return values


if __name__ == "__main__":
    path = Path.home() / ".env"
    if not path.exists():
        # A clean exit lets launchd wait for provisioning without a restart loop.
        print(f"Hermes is offline: provision {path} and restart the daemon", file=sys.stderr)
        sys.exit(0)
    os.environ.update(credentials(path))

    # An empty --tls-ca-file= leaves Grafana MCP on the system trust store.
    ca = Path.home() / "grafana-ca.crt"
    os.environ["GRAFANA_CA_FILE"] = str(ca) if ca.exists() else ""

    # Hermes requires these directories to exist for managed installations.
    profile = Path(os.environ["HERMES_HOME"])
    for override in (profile / ".env", profile / ".op.env"):
        if override.exists() and override.stat().st_size:
            sys.exit(f"Unexpected profile override {override}; configure only {path}")
    for name in ("cron", "sessions", "logs", "memories"):
        (profile / name).mkdir(mode=0o700, parents=True, exist_ok=True)

    # Bind our Discord adapter before Hermes puts its wheel first on sys.path.
    import plugins

    if Path(plugins.__file__).parent != Path(os.environ["HERMES_BUNDLED_PLUGINS"]):
        sys.exit("The Aegis Hermes plugins could not be loaded")
    from hermes_cli.main import main

    sys.exit(main())
