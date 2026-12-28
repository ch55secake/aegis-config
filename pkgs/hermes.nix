{ stdenv, runCommand, makeWrapper, hermes-agent }:

let
  # The gateway needs the messaging Python environment (including MCP).
  # The full CLI also builds the TUI/web frontends and their pnpm store.
  upstream = hermes-agent.packages.${stdenv.hostPlatform.system}.messaging;
  venv = upstream.hermesVenv;
in
runCommand "hermes-gateway" {
  nativeBuildInputs = [ makeWrapper ];
} ''
  root="$out/share/hermes"
  mkdir -p "$root"
  cp ${../config/hermes/start.py} "$root/hermes"
  cp ${../config/hermes/config.yaml} "$root/config.yaml"
  cp -R ${hermes-agent}/plugins ${hermes-agent}/locales "$root"
  ln -s ${upstream.installStampFile} "$root/install-stamp.json"

  # Upstream's allow_bots=mentions admits every bot before the user gate.
  # Check the actual Discord webhook before even creating a thread.
  chmod u+w "$root/plugins/platforms/discord"
  patch -d "$root" -p1 --fuzz=0 < ${./hermes-discord.patch}

  makeWrapper ${venv}/bin/python3 "$out/bin/hermes-gateway" \
    --add-flags "$root/hermes gateway run --external-supervisor" \
    --set HERMES_INSTALL_ROOT "$root" \
    --set HERMES_MANAGED_DIR "$root" \
    --set HERMES_BUNDLED_PLUGINS "$root/plugins" \
    --set HERMES_BUNDLED_LOCALES "$root/locales"
''
