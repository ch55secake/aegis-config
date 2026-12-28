{ config, lib, pkgs, hermes, ... }:

let
  stardust = pkgs.callPackage ./pkgs/stardust.nix { };
  hermesHome = "/var/lib/hermes";
in
{
  # Determinate owns the Nix installation and daemon.
  nix.enable = false;

  nixpkgs.hostPlatform = "aarch64-darwin";

  nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [ "terraform" ];

  networking.hostName = "aegis";
  networking.computerName = "aegis";
  networking.localHostName = "aegis";

  users.users.oscar = {
    name = "oscar";
    home = "/Users/oscar";
  };

  users.users._stardust = {
    uid = 536;
    gid = 536;
    home = "/var/lib/stardust";
    createHome = true;
    shell = "/usr/bin/false";
    description = "Stardust telemetry agent";
  };

  users.groups._stardust = {
    gid = 536;
    description = "Stardust telemetry agent";
  };

  users.users._hermes = {
    uid = 537;
    gid = 537;
    home = hermesHome;
    createHome = true;
    shell = "/usr/bin/false";
    description = "Hermes alert investigator";
  };

  users.groups._hermes = {
    gid = 537;
    description = "Hermes alert investigator";
  };

  users.knownUsers = [ "_stardust" "_hermes" ];
  users.knownGroups = [ "_stardust" "_hermes" ];

  # Exact Nix store executables and arguments. Cache maintenance runs as
  # the builder account; only the two launchd recovery actions need root.
  security.sudo.extraConfig = ''
    _hermes ALL=(oscar) NOPASSWD: NOSETENV: ${hermes.novaCache} status, ${hermes.novaCache} clean
    _hermes ALL=(root) NOPASSWD: NOSETENV: ${hermes.monitor} stardust, ${hermes.monitor} node_exporter
  '';

  system.primaryUser = "oscar";

  system.defaults.loginwindow.GuestEnabled = false;

  environment.systemPackages = with pkgs; [
    vim
    curl
    wget
    jq
    ripgrep
    fd
  ];

  programs.zsh.enable = true;
  # Home Manager runs compinit after collecting the user's completions.
  programs.zsh.enableGlobalCompInit = false;

  homebrew = {
    enable = true;
    prefix = "${config.users.users.oscar.home}/homebrew";
    taps = [ "anomalyco/tap" "ch55secake/tap" ];
    brews = [
      "anomalyco/tap/opencode-v2"
      "ch55secake/tap/inforest"
    ];

    onActivation = {
      autoUpdate = true;
      upgrade = true;
    };
  };

  services.openssh = {
    enable = true;
    extraConfig = ''
      PasswordAuthentication no
      KbdInteractiveAuthentication no
      PermitRootLogin no
      AllowUsers oscar
    '';
  };

  services.tailscale.enable = true;

  services.prometheus.exporters.node = {
    enable = true;
    listenAddress = "0.0.0.0";
    port = 9100;
  };

  launchd.daemons.stardust = {
    command = "${stardust}/bin/stardust --listen 127.0.0.1:28787";
    serviceConfig = {
      Label = "com.ch55secake.stardust";
      UserName = "_stardust";
      GroupName = "_stardust";
      InitGroups = true;
      RunAtLoad = true;
      KeepAlive = {
        SuccessfulExit = false;
      };
      ThrottleInterval = 5;
      StandardOutPath = "/var/lib/stardust/stdout.log";
      StandardErrorPath = "/var/lib/stardust/stderr.log";
    };
  };

  launchd.daemons.hermes = {
    command = "${hermes}/bin/hermes-gateway";
    environment = {
      HOME = hermesHome;
      HERMES_HOME = "${hermesHome}/.hermes";
      HERMES_MANAGED = "true";
      GATEWAY_ALLOW_ALL_USERS = "false";
      DISCORD_ALLOW_ALL_USERS = "false";
      DISCORD_COMMAND_SYNC_POLICY = "off";
      DISCORD_HISTORY_BACKFILL = "false";
      # A resolution immediately after a firing alert is a separate message,
      # not a continuation of the webhook's earlier mention.
      HERMES_DISCORD_TEXT_BATCH_DELAY_SECONDS = "0";
    };
    path = [ pkgs.mcp-grafana "/usr/bin" "/bin" "/usr/sbin" "/sbin" ];
    serviceConfig = {
      Label = "com.ch55secake.hermes";
      UserName = "_hermes";
      GroupName = "_hermes";
      InitGroups = true;
      WorkingDirectory = hermesHome;
      Umask = 63; # 0077
      RunAtLoad = true;
      KeepAlive.SuccessfulExit = false;
      ThrottleInterval = 60;
      StandardOutPath = "${hermesHome}/stdout.log";
      StandardErrorPath = "${hermesHome}/stderr.log";
    };
  };

  power.restartAfterPowerFailure = true;

  system.activationScripts.pmset.text = ''
    pmset -a sleep 0 disksleep 0 displaysleep 10 powernap 0 womp 1
  '';

  system.activationScripts.firewall.text = ''
    /usr/libexec/ApplicationFirewall/socketfilterfw --setglobalstate on
    /usr/libexec/ApplicationFirewall/socketfilterfw --setstealthmode on
  '';

  system.activationScripts.node-exporter-firewall.text = ''
    fw=/usr/libexec/ApplicationFirewall/socketfilterfw
    bin=${config.services.prometheus.exporters.node.package}/bin/prometheus-node-exporter
    $fw --add "$bin" >/dev/null 2>&1 || true
    $fw --unblockapp "$bin" >/dev/null 2>&1 || true
  '';

  system.activationScripts.spotlight.text = ''
    mdutil -a -i off
  '';

  system.activationScripts.softwareupdate.text = ''
    defaults write /Library/Preferences/com.apple.SoftwareUpdate AutomaticallyInstallMacOSUpdates -bool false
    defaults write /Library/Preferences/com.apple.SoftwareUpdate AutomaticDownload -bool false
  '';

  system.stateVersion = 6;
}
