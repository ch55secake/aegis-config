{ lib, buildGo127Module, fetchFromGitHub }:

buildGo127Module {
  pname = "stardust";
  version = "0.0.29";

  src = fetchFromGitHub {
    owner = "ch55secake";
    repo = "stardust";
    rev = "v0.0.29";
    hash = "sha256-fd1wrcCZopWUo2Ki7tEthsYv4l9/H1d/U7APSZP5Z/E=";
  };

  vendorHash = "sha256-idQnorL3d9Mi4uAw5AQkwKz3/6WiSwtk152R0HavIn8=";

  subPackages = [ "cmd/stardust" ];

  ldflags = [
    "-s"
    "-w"
    "-X"
    "main.version=0.0.29"
  ];
}
