# Hermes alert investigations and repairs

Grafana posts in the existing Discord alerts channel. When a firing notification
mentions Hermes, it opens a thread and uses `deepseek-v4.1-flash` through
OpenCode Go to investigate. Allowlisted users can reply in that thread without
another mention, or mention Hermes in the channel to start a new investigation.

Hermes reads alert rules, dashboards, Prometheus metrics and Loki logs through
Grafana MCP. Only Aegis and a [paired Rake host](#pair-rake) support repairs.
Other machines are limited to Grafana telemetry.

## Automatic repairs

On a firing alert or repair request, Hermes can act without confirmation.
The `aegis` and `rake` MCP servers each expose four host-specific tools:

* `host_status` reports free space, load, top processes (names only), local
  health checks and, on Aegis, launchd status.
* `build_cache_status` measures eligible Rust incremental caches in Nova workspaces.
* `clean_build_cache` runs below **40 GiB free**. It trims idle Rust crate
  caches in `src/target/debug/incremental`, oldest workspaces first, aiming
  for **48 GiB free**. It takes Nova's storage and replica locks, skips busy
  workspaces and requires an hour of inactivity. The next build may take longer.
* `recover_monitor` checks Stardust or Node Exporter on loopback. Rake also
  supports Process Exporter. After two failed probes it restarts the affected
  monitor and checks health again. Each has a ten-minute restart cooldown.

Each host enforces these limits locally. On Aegis, `_hermes` can run the
exact cache helper actions as `oscar` and the two launchd recovery actions
as root through sudo. The agent has no general shell, file or SSH tools.
It asks an operator in the thread for other repairs.

After `just apply`, mention the bot with “Inspect only: report Aegis free
space, eligible build caches and monitoring service health” to check the tools.
To disable local repairs, remove the `aegis` MCP server, its Discord toolset
and the `_hermes` sudo rules and reapply.

## Pair Rake

The `rake` server connects to a dedicated `hermes-repair` SSH account on
Ubuntu. A forced command accepts only the four tools from Aegis's LAN IP.
The cache helper runs as the Nova owner. Recovery can restart only the
`stardust` and `prometheus-process-exporter` systemd units or the existing
`node_exporter` container. The account has no Docker group membership.

1. After [provisioning Aegis](#provision-aegis), generate a dedicated key on
   Aegis as `oscar`. Keep the private key on Aegis. Create `known_hosts` with
   **one** line: Rake's numeric LAN IPv4 address, a space and the contents of
   `/etc/ssh/ssh_host_ed25519_key.pub` obtained over a trusted admin session.

   ```sh
   mkdir -m 0700 ~/.ssh/hermes-rake
   ssh-keygen -t ed25519 -N '' -C mini-cheesecake@aegis -f ~/.ssh/hermes-rake/id_ed25519
   $EDITOR ~/.ssh/hermes-rake/known_hosts
   ```

2. Use Rake's `playbooks/hermes.yml` with the `.pub` file, Aegis's source
   IPv4 address and a reviewed checkout of this repository. Reapply that
   playbook when the shared `monitor.py` or `nova_cache.py` helpers change.
3. In this checkout on Aegis, run `just enable-rake apply`. This installs
   the key and pin under `/var/lib/hermes-rake` outside the Nix store. Ask
   mini-cheesecake in Discord: “Inspect only: report Rake's free space,
   eligible build caches and all three monitors.” After verifying the result,
   remove the staged private key at `~/.ssh/hermes-rake/id_ed25519`.

To revoke access, remove `/var/lib/hermes-repair/.ssh/authorized_keys` on
Rake. A missing key or host key mismatch fails the Rake request; the gateway
can still investigate alerts and use Aegis tools.

## Provision Aegis

1. Create a bot in the [Discord Developer Portal](https://discord.com/developers/applications)
   and enable **Message Content Intent**. Invite it to the server and grant it
   **View Channel**, **Read Message History**, **Send Messages**, **Create Public
   Threads**, **Send Messages in Threads**, **Embed Links** and **Add Reactions**
   in the alerts channel.
2. Enable Discord Developer Mode and copy the user IDs, channel ID and bot user
   ID. For the Grafana webhook, copy just the numeric `ID` from
   `https://discord.com/api/webhooks/ID/TOKEN`. The [Discord adapter patch](../../pkgs/hermes-discord.patch)
   checks that ID before creating a thread. Other bots, DMs, roles and pairing
   grants cannot authorize messages.
3. Create a Grafana service account with **Viewer** access to the monitored
   dashboards, data sources and alert rules. Get an [OpenCode Go API key](https://opencode.ai/docs/console/harnesses/hermes/).
   DeepSeek requires **Global** under the workspace's **Settings → Privacy → Regions**.
4. On Aegis, apply the configuration to create `_hermes`, then create the
   credentials file outside the checkout:

   ```sh
   just apply
   sudo -u _hermes touch /var/lib/hermes/.env
   sudo chmod 0600 /var/lib/hermes/.env
   sudoedit -u _hermes /var/lib/hermes/.env
   ```

   Replace the placeholders with unquoted values. Use one or more numeric user
   IDs separated by commas without spaces, and exactly one channel ID.

   ```dotenv
   DISCORD_BOT_TOKEN=<bot-token>
   DISCORD_ALLOWED_USERS=<user-id>,<another-user-id>
   DISCORD_ALLOWED_CHANNELS=<alerts-channel-id>
   GRAFANA_DISCORD_WEBHOOK_ID=<webhook-id>
   GRAFANA_URL=https://<grafana-host>
   GRAFANA_SERVICE_ACCOUNT_TOKEN=<viewer-token>
   OPENCODE_GO_API_KEY=<go-api-key>
   ```

   Use the HTTPS base URL directly. Grafana MCP sends the token before an HTTP
   redirect, so Hermes rejects plain HTTP URLs.

5. If Grafana uses a private CA such as Caddy's local authority, copy its
   **public root certificate** in PEM format from a trusted source to Aegis.
   Install it for Grafana MCP only:

   ```sh
   sudo install -o _hermes -g _hermes -m 0600 ~/hermes-grafana-ca.crt /var/lib/hermes/grafana-ca.crt
   ```

   Without this file, Grafana MCP uses the system trust store.

6. Start Hermes. Repeat the restart after changing credentials, IDs or the CA
   certificate. Hermes stays offline if the credentials or user list are invalid.

   ```sh
   sudo launchctl kickstart -k system/com.ch55secake.hermes
   sudo launchctl print system/com.ch55secake.hermes
   sudo tail -n 50 /var/lib/hermes/stderr.log
   ```

## Connect Grafana

Edit the existing **Discord** contact point. Leave **Show Message in Embed**
off and set **Message Content** to the following, replacing `HERMES_BOT_ID`
with the bot's numeric user ID. If the message is already customized, prepend
only the first line to the existing template.

```gotemplate
{{ if eq .Status "firing" }}<@HERMES_BOT_ID> Investigate this alert.{{ end }}
{{ template "default.message" . }}
```

Send a firing test notification and ask “What metric triggered this?” in the
new thread. A resolved notification should post without starting a thread.
