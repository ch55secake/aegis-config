# aegis-config

Declarative macOS configuration for the `aegis` Mac mini, powered by Nix.

This is the source of truth for the mini: host settings, packages, shell
configuration, dotfiles, and services are defined here instead of being
configured by hand.

## Stack

* **Determinate Nix** — Nix installation and daemon
* **nix-darwin** — macOS system configuration
* **Home Manager** — user environment and dotfiles
* **Homebrew** — `anomalyco/tap/opencode-v2` and `ch55secake/tap/inforest`
* **Just** — interface for common configuration tasks

On a fresh machine, install Homebrew as `oscar` before the first rebuild:

```bash
git clone --filter=blob:none https://github.com/Homebrew/brew.git ~/homebrew
```

`just rebuild` installs and upgrades both formulae. Home Manager appends
the Homebrew directories to Zsh’s `PATH` for local and SSH sessions so
Nix keeps priority for tools such as ripgrep.

Home Manager checks for `inforest setup` before changing links, then
installs the OpenCode plugin and skill. If that check fails, update
`ch55secake/tap/inforest` to 0.1.15 or newer and repeat the switch.

Home Manager enables automatic local worktree refills when the installed
CLI supports them. Run `inforest prewarm --auto status` to check.

## Services

* `sshd` — key-only SSH via nix-darwin's OpenSSH module
* `tailscaled` — Nix-managed Tailscale daemon
* `prometheus-node-exporter` — monitoring on port 9100
* `stardust` — telemetry agent on `127.0.0.1:28787`, built from
  [`ch55secake/stardust`](https://github.com/ch55secake/stardust), running as
  the dedicated `_stardust` user
* [Hermes](config/hermes/README.md) — investigates Grafana alerts in Discord
  threads using DeepSeek through OpenCode Go. Runs as `_hermes` and can trim
  idle build caches and recover unhealthy monitoring services on Aegis and
  [a paired Rake host](config/hermes/README.md#pair-rake).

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

For the first switch, run the bootstrap command from this checkout.

```bash
sudo nix run github:nix-darwin/nix-darwin#darwin-rebuild -- switch --flake .#aegis
```

After bootstrap, `just rebuild` uses the active system’s `darwin-rebuild`.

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
