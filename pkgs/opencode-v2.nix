{ lib, stdenv, fetchurl, unzip }:

stdenv.mkDerivation (finalAttrs: {
  pname = "opencode-v2";
  version = "2.5.1";

  src = fetchurl {
    url = "https://opencode.ai/files/bin/${finalAttrs.version}/opencode-darwin-arm64.zip";
    hash = "sha256-8kuxfHF2qQZIJ7UJjZU1g67U34mwFDKumav+PmBo5co=";
  };

  nativeBuildInputs = [ unzip ];

  sourceRoot = ".";

  installPhase = ''
    install -Dm755 opencode $out/bin/opencode
  '';

  meta = {
    description = "OpenCode V2 - the AI coding agent for the terminal";
    homepage = "https://github.com/anomalyco/opencode";
    license = lib.licenses.mit;
    mainProgram = "opencode";
    platforms = [ "aarch64-darwin" ];
  };
})
