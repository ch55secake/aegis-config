{ osConfig, pkgs, ... }:

let
  # Only the optional adapters are pinned here. Homebrew owns the CLI.
  forest = pkgs.fetchFromGitHub {
    owner = "ch55secake";
    repo = "infinite-forest";
    rev = "21185fee7502821f0f287299fdccc968a0ab2323";
    hash = "sha256-2IStJtKuOm65QvsD5jg66q8J+fuB/CbtRY89CJfpCvU=";
  };
  agents = "${forest}/integrations";
  opencode-v2 = pkgs.callPackage ./pkgs/opencode-v2.nix { };
in
{
  home.username = "oscar";
  home.homeDirectory = "/Users/oscar";
  home.stateVersion = "26.05";

  home.sessionPath = [ "${osConfig.homebrew.prefix}/bin" ];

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
    opencode-v2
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
    zoxide
  ];

  home.file = {
    ".agents/skills/inforest/SKILL.md".source = "${agents}/skills/inforest/SKILL.md";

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

    shellAliases = {
      rebuild = "sudo nix run github:nix-darwin/nix-darwin#darwin-rebuild -- switch --flake ~/Projects/aegis-config";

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
      update = "cd ~/Projects/aegis-config && nix flake update && rebuild";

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
    "opencode/plugins/inforest.js".source = "${agents}/opencode/inforest.js";
    "opencode/AGENTS.md".source = pkgs.concatText "opencode-agents.md" [
      ./config/opencode/AGENTS.md
      "${agents}/AGENTS.md"
    ];
    "opencode/skills/api-design/SKILL.md".source = ./config/opencode/skills/api-design/SKILL.md;
    "opencode/skills/decisions/SKILL.md".source = ./config/opencode/skills/decisions/SKILL.md;
    "opencode/skills/simplify/SKILL.md".source = ./config/opencode/skills/simplify/SKILL.md;
    "opencode/skills/swarm/SKILL.md".source = ./config/opencode/skills/swarm/SKILL.md;
    "helix/config.toml".source = ./config/helix/config.toml;
  };

  programs.home-manager.enable = true;
}
