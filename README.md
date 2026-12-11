# aegis-config

Declarative macOS configuration for the `aegis` Mac mini, powered by Nix.

This is the source of truth for the mini: host settings, packages, shell
configuration, dotfiles, and services are defined here instead of being
configured by hand.

## Stack

* **Determinate Nix** — Nix installation and daemon
* **nix-darwin** — macOS system configuration
* **Home Manager** — user environment and dotfiles
* **Just** — interface for common configuration tasks

There is no Homebrew on this machine. CLI tools live in Nix / Home Manager;
GUI applications are intentionally absent.

## Services

* `sshd` — key-only SSH via nix-darwin's OpenSSH module
* `tailscaled` — Nix-managed Tailscale daemon
* `prometheus-node-exporter` — monitoring on port 9100
* `stardust` — telemetry agent on `127.0.0.1:28787`, built from
  [`ch55secake/stardust`](https://github.com/ch55secake/stardust), running as
  the dedicated `_stardust` user

All services are system LaunchDaemons, so they start at boot without a GUI
login. The machine is expected to sit at the login window.

## FileVault

FileVault is currently **on**. With FileVault on, every reboot needs the
password at the physical console before SSH, Tailscale, or any service comes
up; there is no supported remote unlock and `fdesetup authrestart` only helps
for planned reboots.

For unattended boots, disable it:

```bash
sudo fdesetup disable
```

Then keep the machine physically secure and protect secrets separately (SSH
key passphrases, 1Password/age, or an encrypted APFS volume).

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
│   └── stardust.nix
├── config/
│   ├── helix/
│   └── opencode/
└── network/            # on-demand LAN scan flake
```
