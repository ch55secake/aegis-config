# aegis-config
# Usage: just <command>

# Show available commands by default
default:
    @just --list

# Validate the flake without changing the machine
check:
    nix flake check

# Apply nix-darwin + Home Manager configuration
rebuild:
    sudo /run/current-system/sw/bin/darwin-rebuild switch --flake .

# Check first, then rebuild
apply: check rebuild

# Install the dedicated key and pinned host for Hermes's Rake tools
enable-rake:
    sudo install -d -o root -g _hermes -m 0750 /var/lib/hermes-rake
    sudo install -o _hermes -g _hermes -m 0600 "$HOME/.ssh/hermes-rake/id_ed25519" /var/lib/hermes-rake/
    sudo install -o root -g _hermes -m 0640 "$HOME/.ssh/hermes-rake/known_hosts" /var/lib/hermes-rake/

# Update all flake inputs
update:
    nix flake update

# Update inputs, validate, then rebuild
upgrade: update check rebuild

# Show what has changed in the config repo
diff:
    git diff

# Show repo status
status:
    git status --short

# Garbage collect old Nix store paths
gc:
    nix-collect-garbage -d

# Open an on-demand shell with network tools
network:
    nix develop .#network

# Scan the LAN (defaults to 192.168.1.0/24)
scan cidr="192.168.1.0/24":
    nix run .#scan -- {{cidr}}
