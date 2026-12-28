# Hermes alert investigations and repairs

Grafana posts in the existing Discord alerts channel. When a firing notification
mentions Hermes, it opens a thread and uses `deepseek-v4.1-flash` through
OpenCode Go to investigate. Allowlisted users can reply in that thread without
another mention, or mention Hermes in the channel to start a new investigation.

Hermes reads alert rules, dashboards, Prometheus metrics and Loki logs through
Grafana MCP. Access to other LAN machines is limited to Grafana telemetry.

## Automatic repairs on Aegis

On a firing alert or repair request, Hermes can act without confirmation. The
local `aegis` MCP server exposes four tools:

* `host_status` reports free space, load, top processes (names only), launchd
  status and local health checks.
* `build_cache_status` measures eligible Rust incremental caches in Nova workspaces.
* `clean_build_cache` runs below **40 GiB free**. It trims idle Rust crate
  caches in `src/target/debug/incremental`, oldest workspaces first, aiming
  for **48 GiB free**. It takes Nova's storage and replica locks, skips busy
  workspaces and requires an hour of inactivity. The next build may take longer.
* `recover_monitor` checks Stardust or Prometheus Node Exporter on loopback.
  After two failed probes it restarts the corresponding launchd job, then
  checks health again. Each job has a ten-minute restart cooldown.

The helpers enforce these limits locally. `_hermes` can run only the exact
cache helper actions as `oscar` and the two monitor recovery actions as root
through sudo. The agent has no shell, arbitrary file operations or SSH tools.
For other repairs, it asks an operator in the thread.

After `just apply`, mention the bot with “Inspect only: report Aegis free
space, eligible build caches and monitoring service health” to check the tools.
To disable local repairs, remove the `aegis` MCP server, its Discord toolset
and the `_hermes` sudo rules and reapply.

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
