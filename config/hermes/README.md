# Hermes alert investigations

Grafana posts in the existing Discord alerts channel. When a firing notification
mentions Hermes, it opens a thread and uses `deepseek-v4.1-flash` through
OpenCode Go to investigate. Allowlisted users can reply in that thread without
another mention, or mention Hermes in the channel to start a new investigation.

The Discord agent can read alert rules, dashboards, Prometheus metrics and Loki
logs through Grafana MCP. Its view of LAN machines is limited to the telemetry
available in Grafana. It has no shell or SSH tools.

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
