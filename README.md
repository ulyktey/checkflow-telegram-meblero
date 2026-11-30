# Telegram Receipt Inbox

Standalone application for collecting, extracting, and reviewing receipts from one selected Telegram chat or channel.

The product is one Python project split into three runtime containers: FastAPI app, Python worker, and React UI. Shared Python modules live under `application/shared`. PostgreSQL is a private external dependency.

Feature specifications and their task breakdowns live under [`specs/`](specs/).

## Cloudflare Access setup

1. Create a Cloudflare Access self-hosted application for the public HTTPS hostname.
2. Add an allow policy for one or two reviewer email addresses.
3. Route the Cloudflare Tunnel hostname to the UI listener (`ui:8080` on the Compose network, or the configured localhost bind port for a local tunnel).
4. Set `AUTH_MODE=cloudflare`, `CLOUDFLARE_ACCESS_TEAM_DOMAIN`, `CLOUDFLARE_ACCESS_AUD`, `ALLOWED_REVIEWER_EMAILS`, and `PUBLIC_ORIGIN` in the deployment environment.
5. Keep the origin reachable only through the tunnel/private ingress. Do not publish the FastAPI, worker, or PostgreSQL ports.

Cloudflare Access authenticates the browser session and forwards `Cf-Access-Jwt-Assertion`. FastAPI verifies the signature using the team JWKS and checks issuer, application audience, time claims, and the configured reviewer allowlist on each application request.

## Local container configuration

Copy `.env.example` to `.env`, replace the database URL and encryption key, and provide a private PostgreSQL service. The sample uses `AUTH_MODE=local`; it skips Cloudflare Access JWT validation and only accepts a localhost `PUBLIC_ORIGIN`. Compose binds the UI to `127.0.0.1` so local mode is not exposed to your network. Apply SQL migrations in numeric order from `migrations/` to that database before using database-backed features, then start the three app containers with `docker compose up --build`. Open `http://127.0.0.1:8080`. The Settings screen can store an OpenAI key encrypted with `APP_ENCRYPTION_KEY`; an environment-provided key remains available as a fallback. Do not commit `.env` or real credentials.

For a Cloudflare-protected deployment, change `AUTH_MODE` to `cloudflare` and provide the Access settings above. In this mode, FastAPI requires and validates `Cf-Access-Jwt-Assertion` on application requests.

See [DEPLOYMENT.md](DEPLOYMENT.md) for health checks, restart behavior, migration steps, and coordinated database/media backup and restore guidance.
