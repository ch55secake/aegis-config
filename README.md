# aegis-config

Declarative macOS configuration for the `aegis` Mac mini, powered by Nix.

This is the source of truth for the mini: host settings, packages, shell
configuration, dotfiles, and services are defined here instead of being
configured by hand.

## Stack

* **Determinate Nix** — Nix installation and daemon
* **nix-darwin** — macOS system configuration
* **Home Manager** — user environment and dotfiles
* **Homebrew** — `inforest` from `ch55secake/tap`
* **Just** — interface for common configuration tasks

On a fresh machine, install Homebrew as `oscar` before the first rebuild:

```bash
git clone --filter=blob:none https://github.com/Homebrew/brew.git ~/homebrew
```

`just rebuild` manages the tap and formula through nix-darwin. Home Manager
adds `~/homebrew/bin` to `PATH` for local and SSH sessions.

## Services

* `sshd` — key-only SSH via nix-darwin's OpenSSH module
* `tailscaled` — Nix-managed Tailscale daemon
* `prometheus-node-exporter` — monitoring on port 9100
* `stardust` — telemetry agent on `127.0.0.1:28787`, built from
  [`ch55secake/stardust`](https://github.com/ch55secake/stardust), running as
  the dedicated `_stardust` user
* [Hermes](config/hermes/README.md) — investigates Grafana alerts in Discord
  threads using DeepSeek through OpenCode Go. Runs as `_hermes` and can trim
  idle build caches and recover unhealthy monitoring services on Aegis.

All services are system LaunchDaemons, so they start at boot without a GUI
login. The machine is expected to sit at the login window.

The mini stays awake with Power Nap off, wakes on network access and
restarts after a power failure. Only the startup volume has Spotlight
indexing disabled by this configuration. Schedule macOS updates manually
because automatic downloads and macOS installs are disabled.

The application firewall runs in stealth mode. Each switch allows the
current node exporter executable so Prometheus can keep scraping port 9100
when its Nix store path changes.

## FileVault

FileVault is **off** so the mini boots unattended. Keep the machine physically
secure and protect secrets separately (SSH key passphrases, 1Password/age, or
an encrypted APFS volume).

If you ever re-enable it, every reboot needs the password at the physical
console before SSH, Tailscale, or any service comes up; there is no supported
remote unlock and `fdesetup authrestart` only helps for planned reboots.

## Commands

```bash
just            # list commands
just check      # validate the flake
just rebuild    # apply nix-darwin + Home Manager
just update     # update flake inputs
just gc         # garbage collect
```

The `justfile` uses `nix run github:nix-darwin/nix-darwin#darwin-rebuild`,
so it works even before `darwin-rebuild` is on `PATH`.

## Structure

```text
aegis-config/
├── flake.nix
├── flake.lock
├── configuration.nix   # host + services
├── home.nix            # user environment + dotfiles
├── justfile
├── keys/
│   └── aegis.pub       # mini's public key for Git signature verification
├── pkgs/
│   ├── hermes.nix
│   └── stardust.nix
├── config/
│   ├── helix/
│   ├── hermes/
│   └── opencode/
└── network/            # on-demand LAN scan flake
```
