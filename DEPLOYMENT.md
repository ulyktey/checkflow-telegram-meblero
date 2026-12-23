# Container deployment

## Services and ingress

The root Compose project runs three application services from images built from this repository, plus PostgreSQL:

- `ui`: static React assets behind Nginx on port 8080. This is the only published service. It binds to `127.0.0.1:8080`, for the host Nginx to reach.
- `app`: FastAPI on port 8000, exposed only to the Compose network. Its readiness check requires a successful PostgreSQL connection.
- `worker`: Python Telegram poller and receipt extractor, exposed only to the Compose network. Its health check uses a loop heartbeat.
- `db`: PostgreSQL on the private Compose network, without a published port. Database files persist in the named volume `receipt_inbox_postgres`.

App and worker connect to PostgreSQL using the private Compose hostname `db`; Compose builds the connection URL from `.env` values `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`. Receipt photos are kept in the named Docker volume `receipt_inbox_media`, shared by the app and worker; parsed fields, Telegram text, and review history are in PostgreSQL. Both named volumes persist when containers are replaced. Deleting a project permanently removes its receipt rows and image files, freeing space in the media volume. Do not run `docker compose down -v` unless intentionally deleting both database and media data.

Set the variables in `.env.example` in a protected `.env` file. Generate `POSTGRES_PASSWORD` with `openssl rand -hex 32`; this URL-safe password is used by both PostgreSQL and the internally built `DATABASE_URL`. Set `APP_ENCRYPTION_KEY` to a separate generated secret. Set `OPENAI_API_KEY` and `OPENAI_MODEL` in the server `.env`; neither credential nor model can be set from the UI. For the VPS, set `AUTH_MODE=cloudflare`, `PUBLIC_ORIGIN=https://admin.meblero.com.ua`, the Cloudflare Access team domain, and application audience. Configure reviewer email access only in the Cloudflare Access policy; the app verifies JWT signature, issuer, audience, and expiry, then records the signed email for audit. Set `IMAGE_PREFIX=ghcr.io/ulyktey/checkflow-telegram-meblero`; GitHub Actions supplies the release tag. Back up `APP_ENCRYPTION_KEY` with the database.

The API and worker images run as UID/GID 10001 with a read-only container root, dropped Linux capabilities, and a private writable media volume. Only the UI port is published. Keep the UI bound to loopback behind host Nginx and Cloudflare Access; do not publish app or database ports.

## Direct VPS ingress with host Nginx

This setup does not use Cloudflare Tunnel. DNS for `admin.meblero.com.ua` should point to the VPS through Cloudflare proxying. Keep the UI published only on `127.0.0.1:8080`; do not expose ports 8000 or 5432. The example Nginx server block uses `/etc/ssl/cloudflare/meblero-origin.pem` and `.key`, for a Cloudflare Origin certificate covering `meblero.com.ua` and `*.meblero.com.ua`; set Cloudflare SSL/TLS to **Full (strict)**. Keep the VPS firewall restricted to web requests through Cloudflare and SSH from trusted addresses. Create a Cloudflare Access self-hosted application for the exact admin hostname and add the intended reviewer allow policy. The API verifies the Access JWT; Nginx forwards its assertion header to the app.

## GitHub Actions deployment

`.github/workflows/deploy.yml` runs for each push to `main` and on manual dispatch. It builds and pushes immutable commit-tagged app, worker, and UI images to GHCR, then connects by SSH, transfers the Compose file and numbered SQL migration scripts, starts PostgreSQL, applies any migrations not recorded in the database migration ledger, deploys the images without building on the VPS, and checks health. Each migration and its ledger entry are committed in one database transaction. A failed health check restores the last successfully deployed image tag when available. The deployment never removes Docker volumes.

The VPS does not need a checkout of the application source. A typical persistent deployment directory is `/home/deploy/checkflow/` and contains:

- `compose.yaml`: copied from the pushed commit on every deployment. The deploy script validates it and restores the prior file if the update fails.
- `.env`: created once on the VPS with production secrets and configuration. The workflow never copies or replaces it.
- `.deployed-image-tag`: written by a successful deploy so the next failed deploy can roll back.
- Docker volumes `receipt_inbox_media` and `receipt_inbox_postgres`: hold receipt files and PostgreSQL data and are left untouched by deployments.

The container images in GHCR contain the application code. Host Nginx configuration and its TLS certificate remain under `/etc/nginx/` and are provisioned separately; normal application pushes do not replace them.

### Optional Telegram intake bot

The workflow also publishes a bot image. To enable it on the VPS, configure
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_CHANNEL_ID`, and
`TELEGRAM_BOT_ALLOWED_USER_IDS` in the server's protected `.env`, and set
`COMPOSE_PROFILES=bot`. Add the bot to the destination channel with posting rights,
and configure that channel as a monitored source in the existing application.
The deploy script checks the bot's health when its profile is enabled. Only one
process may poll a given bot token: stop the local test bot before enabling the
production instance. Do not copy the local test channel ID to production.

In repository settings, open **Secrets and variables → Actions** and add these repository variables and secrets:

| Name | Type | Value |
| --- | --- | --- |
| `DEPLOY_HOST` | variable | VPS public hostname or IP |
| `DEPLOY_USER` | variable | Dedicated SSH user with Docker access and access to the deployment directory |
| `DEPLOY_PATH` | variable | Absolute directory on VPS containing `compose.yaml` and production `.env` |
| `GHCR_USERNAME` | variable | GitHub username whose token can read the private packages |
| `DEPLOY_SSH_KEY` | secret | Private SSH key for the dedicated deploy user |
| `DEPLOY_KNOWN_HOSTS` | secret | Pinned SSH host key entry for the VPS |
| `GHCR_PULL_TOKEN` | secret | GitHub personal access token (classic) with `read:packages` and permission to read these GHCR packages |

The workflow uses its own `GITHUB_TOKEN` to publish packages. Keep the packages private and grant the pull token only the access it needs. Repository-level Actions secrets work for private repositories without requiring paid deployment-environment features. Install Docker Engine and the Docker Compose plugin on the VPS before the first workflow run. The deploy user must be able to run `docker compose` without an interactive sudo prompt; do not give the GitHub runner a root password. Place the production `.env` in `DEPLOY_PATH` before deployment and set its `IMAGE_PREFIX` to `ghcr.io/ulyktey/checkflow-telegram-meblero`.

Before the first workflow run, create `DEPLOY_PATH`, put the production `.env` there, and make sure the deploy user can write to it and run Docker Compose. Each workflow run transfers the current `compose.yaml`, migration scripts, and deployment script to a temporary directory on the VPS. Keep `DEPLOY_PATH` stable and ensure the deploy user can write `.deployed-image-tag` in it.

## First deployment and database migrations

1. Set `POSTGRES_DB`, `POSTGRES_USER`, and a URL-safe `POSTGRES_PASSWORD` in `.env`. PostgreSQL runs as the private Compose service `db`, without a published port.
2. Set `AUTH_MODE=cloudflare`, Cloudflare Access team domain, application audience, public origin, and `APP_ENCRYPTION_KEY`. Configure allowed reviewer emails in Cloudflare Access, not the app environment.
3. On the VPS, install Docker Engine and the Compose plugin. Create the deployment directory and its production `.env`. The first successful GitHub Actions deployment starts PostgreSQL and initializes the schema by applying the numbered SQL files from the repository; no database dump or files from a Mac are needed.
4. Configure the Nginx and Cloudflare Access ingress described above. After the first healthy release, pushes to `main` deploy automatically.

For a manual local startup, apply the numbered SQL files from `migrations/` to the local PostgreSQL container before starting app services. For a deployed VPS database, let the GitHub Actions workflow apply migrations. Do not delete the `receipt_inbox_postgres` volume when deploying; it contains the application data.

## Health checks

After a healthy rollout, the deploy script runs `python -m shared.repair_receipt_totals --apply`
inside the worker. This idempotent repair uses cached provider output to correct totals truncated
by the legacy three-digit evidence parser, without making OpenAI requests. Matching automatic
reviews follow the corrected amount; human-reviewed values and decisions are preserved.
Requests to retry recognition do not count as manual edits. Previously repaired extractions
whose automatic reviews were left behind are reconciled using their immutable repair history.
Each correction appends an audit event containing the previous and corrected values. All changes
commit in one transaction. Run the same command without `--apply` for a read-only preview.

Run `docker compose ps` and confirm the UI, app, worker, and database show `healthy`. The API readiness route checks PostgreSQL; Nginx checks its local UI listener; the worker heartbeat detects a stopped or stalled main loop. Docker restarts exited containers according to the restart policy. Review logs with `docker compose logs -f db app worker ui`.

## Coordinated backup

For a consistent recovery point, stop the app and worker before backing up PostgreSQL and media. Keep the database dump, media archive, and `APP_ENCRYPTION_KEY` backup together in encrypted off-host storage.

```sh
docker compose stop app worker
docker compose exec -T db sh -c 'pg_dump --format=custom --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > receipt-inbox.dump
mkdir -p backups
docker run --rm \
  -v receipt_inbox_media:/data:ro \
  -v "$PWD/backups:/backup" \
  alpine:3.20 tar -czf /backup/receipt-inbox-media.tar.gz -C /data .
docker compose start app worker
```

Protect backups as sensitive receipt data. Verify backups by restoring them to an isolated database and a separate Docker volume on a regular schedule.

## Restore

Restore into a private PostgreSQL database and an empty media volume, with app and worker stopped. Import the matching `APP_ENCRYPTION_KEY` before restarting; without it, encrypted Telegram and provider credentials cannot be read.

```sh
docker compose stop app worker
docker compose exec -T db sh -c 'pg_restore --clean --if-exists --no-owner --dbname="$POSTGRES_DB"' < receipt-inbox.dump
docker run --rm \
  -v receipt_inbox_media:/data \
  -v "$PWD/backups:/backup:ro" \
  alpine:3.20 sh -c 'tar -xzf /backup/receipt-inbox-media.tar.gz -C /data'
docker compose up -d db app worker ui
docker compose ps
```

For a restore test or a separate environment, create a fresh named media volume first and substitute its name in the command. Do not merge an archive into a non-empty volume unless that is intentional.
