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
