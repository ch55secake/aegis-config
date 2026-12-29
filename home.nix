{ osConfig, pkgs, lib, ... }:

let
  brew = osConfig.homebrew.prefix;
  inforest = "${brew}/bin/inforest";
in
{
  home.username = "oscar";
  home.homeDirectory = "/Users/oscar";
  home.stateVersion = "26.05";

  home.sessionVariables = {
    EDITOR = "hx";
    VISUAL = "hx";
  };

  home.packages = with pkgs; [
    ansible
    bat
    btop
    bun
    cargo
    cargo-audit
    cargo-binstall
    cargo-deny
    cargo-edit
    cargo-expand
    cargo-make
    cargo-nextest
    cargo-watch
    ccache
    clippy
    delve
    eza
    fswatch
    gh
    go
    go-tools
    gofumpt
    golangci-lint
    gomodifytags
    gopls
    gotestsum
    gotools
    grpcurl
    helix
    just
    k9s
    kubectl
    kubeconform
    kubernetes-helm
    nixfmt
    nodejs
    openjdk17
    poetry
    pre-commit
    protobuf
    protoc-gen-go
    protoc-gen-go-grpc
    python3
    rust-analyzer
    rustc
    rustfmt
    sccache
    shellcheck
    shfmt
    terraform
    tmux
    uv
    yamllint
  ];

  # Check before Home Manager removes the previous generation's plugin and skill.
  home.activation.checkInforest = lib.hm.dag.entryBefore [ "writeBoundary" ] ''
    if ! "${inforest}" setup --opencode --help >/dev/null 2>&1; then
      echo "OpenCode setup requires ch55secake/tap/inforest 0.1.15 or newer." >&2
      exit 1
    fi
  '';

  home.activation.inforest = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
    run "${inforest}" setup --opencode
    if "${inforest}" prewarm --auto status >/dev/null 2>&1; then
      run "${inforest}" prewarm --auto on
    fi
  '';

  home.file = {
    # Silence the macOS login message
    ".hushlogin".text = "";

    # SSH key trusted for Git signature verification
    ".config/git/allowed_signers".text = ''
      oscardjbackup@gmail.com ${builtins.readFile ./keys/aegis.pub}
    '';
  };

  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;

    settings = {
      "*" = {
        AddKeysToAgent = "yes";
      };

      "github.com" = {
        HostName = "github.com";
        AddKeysToAgent = "yes";
        UseKeychain = "yes";
        IdentitiesOnly = true;
        IdentityFile = "/Users/oscar/.ssh/id_ed25519";
      };
    };
  };

  programs.git = {
    enable = true;

    settings = {
      user = {
        name = "ch55secake";
        email = "oscardjbackup@gmail.com";
      };

      init.defaultBranch = "main";
      pull.rebase = true;
      push.autoSetupRemote = true;

      gpg.ssh.allowedSignersFile = "/Users/oscar/.config/git/allowed_signers";
    };

    signing = {
      key = "/Users/oscar/.ssh/id_ed25519.pub";
      format = "ssh";
      signByDefault = true;
    };
  };

  programs.zsh = {
    enable = true;
    envExtra = ''
      # Keep Nix's ripgrep ahead of OpenCode's Brew dependency over SSH too.
      path=("''${(@)path:#${brew}/(bin|sbin)}" ${brew}/bin ${brew}/sbin)
    '';

    shellAliases = {
      rebuild = "just --justfile ~/Projects/aegis-config/justfile rebuild";

      # Navigation
      ".." = "cd ..";
      "..." = "cd ../..";

      # Git
      gst = "git status";
      ga = "git add";
      gc = "git commit";
      gp = "git push";
      gl = "git pull";
      gd = "git diff";
      gch = "git checkout";
      gb = "git branch";

      nr = "nix run";
      netscan = "nix run ~/Projects/aegis-config#scan --";
      update = "just --justfile ~/Projects/aegis-config/justfile upgrade";

      reload = "exec zsh";

      # Better defaults
      grep = "grep --color=auto";
      ll = "ls -lah";

      # Nix config
      nixconfig = "cd ~/Projects/aegis-config";

      k = "kubectl";
    };
  };

  programs.starship = {
    enable = true;
    enableZshIntegration = true;

    settings = {
      format = "$username@$hostname:$directory$git_branch$git_status\n$character";

      username = {
        show_always = true;
        format = "[$user]($style)";
      };

      hostname = {
        ssh_only = false;
        format = "[$hostname]($style)";
      };

      directory = {
        truncation_length = 0;
        truncate_to_repo = false;
        format = "[$path]($style) ";
      };

      character = {
        success_symbol = "[>](bold green)";
        error_symbol = "[>](bold red)";
      };
    };
  };

  programs.fzf = {
    enable = true;
    enableZshIntegration = true;
  };

  programs.zoxide = {
    enable = true;
    enableZshIntegration = true;
  };

  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
  };

  xdg.configFile = {
    "opencode/AGENTS.md".source = ./config/opencode/AGENTS.md;
    "opencode/skills/api-design/SKILL.md".source = ./config/opencode/skills/api-design/SKILL.md;
    "opencode/skills/decisions/SKILL.md".source = ./config/opencode/skills/decisions/SKILL.md;
    "opencode/skills/simplify/SKILL.md".source = ./config/opencode/skills/simplify/SKILL.md;
    "opencode/skills/swarm/SKILL.md".source = ./config/opencode/skills/swarm/SKILL.md;
    "helix/config.toml".source = ./config/helix/config.toml;
  };
}
