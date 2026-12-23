# Telegram Receipt Inbox

Standalone application for collecting, extracting, and reviewing receipts from one selected Telegram chat or channel.

The product is one Python project split into three application containers: FastAPI app, Python worker, and React UI. PostgreSQL runs as a fourth, private Compose container. Shared Python modules live under `application/shared`.

Feature specifications and their task breakdowns live under [`specs/`](specs/).

## Cloudflare Access setup

1. Create a Cloudflare Access self-hosted application for the public HTTPS hostname.
2. Add an allow policy for one or two reviewer email addresses.
3. Route the proxied `admin.meblero.com.ua` hostname to the VPS host Nginx, which proxies to the loopback UI listener on port 8080.
4. Set `AUTH_MODE=cloudflare`, `CLOUDFLARE_ACCESS_TEAM_DOMAIN`, `CLOUDFLARE_ACCESS_AUD`, and `PUBLIC_ORIGIN` in the deployment environment. Configure the allowed email in the Cloudflare Access policy.
5. Keep the origin protected by Cloudflare Access and host Nginx. Do not publish the FastAPI, worker, or PostgreSQL ports.

Cloudflare Access authenticates the browser session and forwards `Cf-Access-Jwt-Assertion`. FastAPI verifies the signature using the team JWKS and checks issuer, application audience, and time claims on each application request. The Access policy is the sole reviewer email allowlist.

## Local container configuration

Copy `.env.example` to `.env`, set `POSTGRES_PASSWORD`, `APP_ENCRYPTION_KEY`, and the server-only `OPENAI_API_KEY` and `OPENAI_MODEL`, then start PostgreSQL with `docker compose up -d db`. Compose builds `DATABASE_URL` internally using the private service name `db`; do not use `localhost` between containers. The sample uses `AUTH_MODE=local`; it skips Cloudflare Access JWT validation and only accepts a localhost `PUBLIC_ORIGIN`. Compose binds the UI to `127.0.0.1` so local mode is not exposed to your network. Apply SQL migrations in numeric order from `migrations/` to that database before using database-backed features, then start the app containers with `docker compose up --build`. Open `http://127.0.0.1:8080`. The UI reports whether OpenAI is configured and shows token usage; only the container environment controls the API key and model. Do not commit `.env` or real credentials.

For a Cloudflare-protected deployment, change `AUTH_MODE` to `cloudflare` and provide the Access settings above. In this mode, FastAPI requires and validates `Cf-Access-Jwt-Assertion` on application requests.

See [DEPLOYMENT.md](DEPLOYMENT.md) for health checks, restart behavior, migration steps, and coordinated database/media backup and restore guidance.

## Telegram intake bot

The optional bot accepts private messages only from configured numeric Telegram user IDs.
It publishes to the existing monitored channel; only the existing importer creates receipt
records. Apply migrations through `029_preserve_project_merge_history.sql` before enabling the service.
Create a bot with BotFather, add it as a channel administrator with posting rights, and
configure `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_CHANNEL_ID` (numeric ID including `-100`),
and `TELEGRAM_BOT_ALLOWED_USER_IDS` (comma-separated numeric user IDs) in the server's
private environment file. Ensure the channel is already configured as an import source.
Start one instance with `docker compose --profile bot up -d --build bot`. Do not run
multiple polling instances using the same token, and do not configure a webhook for it.
The bot requires outbound HTTPS to Telegram; it does not expose an inbound endpoint.

Users send photos or expense text, select a project and optional labels, and confirm.
The label picker starts with labels used for the selected project, including labels
from historical receipts; users can also open the complete list or create a label.
Separate photos can be collected before pressing the done button. Send different objects
in separate submissions. Telegram-protected content may not be forwardable. Photo
captions from the source are not included: the bot generates the channel caption from
the selected project and labels. Text extraction remains subject to the existing review
rules. On an uncertain publication, inspect the channel before cancelling and retrying.
Existing globally unique project names still prevent reusing an archived name; choose a
unique name until archive-name reuse is implemented.

Use /objects or the button shown by /start to browse active and archived projects,
view confirmed expense totals by currency, and archive or restore individual projects.
The bot records the Telegram user ID for each status change. The existing «Загальні»
project cannot be archived from the bot. Finish or cancel an expense draft before
opening project management.
