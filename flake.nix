{
  description = "aegis macOS machine config";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

    nix-darwin = {
      url = "github:nix-darwin/nix-darwin";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    hermes-agent = {
      url = "github:NousResearch/hermes-agent/v1.1.2";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.home-manager.follows = "home-manager";
    };

    network-tools = {
      url = "path:./network";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    inputs@{
      self,
      nixpkgs,
      nix-darwin,
      home-manager,
      hermes-agent,
      network-tools,
      ...
    }:
    let
      systems = [ "aarch64-darwin" ];
    in
    {
      darwinConfigurations."aegis" = nix-darwin.lib.darwinSystem {
        specialArgs = { hermes = self.packages.aarch64-darwin.hermes; };
        modules = [
          ./configuration.nix

          home-manager.darwinModules.home-manager

          {
            home-manager.useGlobalPkgs = true;
            home-manager.useUserPackages = true;
            home-manager.backupFileExtension = "backup";

            home-manager.users.oscar = import ./home.nix;
          }
        ];
      };

      packages = nixpkgs.lib.genAttrs systems (system: {
        hermes = nixpkgs.legacyPackages.${system}.callPackage ./pkgs/hermes.nix { inherit hermes-agent; };
        stardust = nixpkgs.legacyPackages.${system}.callPackage ./pkgs/stardust.nix { };
        opencode-v2 = nixpkgs.legacyPackages.${system}.callPackage ./pkgs/opencode-v2.nix { };
      });

      checks = nixpkgs.lib.genAttrs systems (system:
        let pkgs = nixpkgs.legacyPackages.${system};
        in {
          hermes-repairs = pkgs.runCommand "hermes-repairs" { } ''
            ${pkgs.python3}/bin/python3 -BS ${./config/hermes}/test_repairs.py
            touch "$out"
          '';
        });

      apps = nixpkgs.lib.genAttrs systems (system: {
        scan = network-tools.apps.${system}.scan;
      });

      devShells = nixpkgs.lib.genAttrs systems (system: {
        network = network-tools.devShells.${system}.default;
      });
    };
}
