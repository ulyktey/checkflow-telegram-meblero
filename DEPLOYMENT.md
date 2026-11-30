# Container deployment

## Services and ingress

The root Compose project builds three services from the same repository context:

- `ui`: static React assets behind Nginx on port 8080. This is the only published service. By default it binds to `127.0.0.1:8080`, for a host Cloudflare Tunnel to reach.
- `app`: FastAPI on port 8000, exposed only to the Compose network. Its readiness check requires a successful PostgreSQL connection.
- `worker`: Python Telegram poller and receipt extractor, exposed only to the Compose network. Its health check uses a loop heartbeat.

PostgreSQL is external to Compose and must be private and reachable from the app and worker. Receipt photos are kept as original downloaded files in the named Docker volume `receipt_inbox_media`, shared by the app and worker; parsed fields, Telegram text, and review history are in PostgreSQL. The volume is outside the containers' writable layers, so replacing containers does not duplicate or remove these files. Originals stay available for review until their project is deleted. Deleting a project permanently removes its receipt rows and image files, freeing the corresponding space in the volume. Do not run `docker compose down -v` unless intentionally deleting the entire media volume.

Set the variables in `.env.example` using a deployment secret manager or a protected `.env` file. `AUTH_MODE=local` skips Cloudflare JWT validation and is only for a single computer; Compose binds the UI to `127.0.0.1`. For an Access-protected deployment, set `AUTH_MODE=cloudflare` and supply the team domain, application audience, reviewer email allowlist, and public HTTPS origin. `APP_ENCRYPTION_KEY` must be durable and identical in app and worker: it decrypts stored Telegram sessions and workspace OpenAI credentials. Keep a secure backup of this key with the database backup. `OPENAI_API_KEY` is an optional fallback; the Settings UI can save a workspace key encrypted in PostgreSQL.

The API and worker images run as UID/GID 10001 with a read-only container root, dropped Linux capabilities, and a private writable media volume. Only the UI port is published. If a public ingress is needed, bind it behind the authenticated Cloudflare Tunnel and firewall; do not publish app or database ports.

## First deployment

1. Create a private PostgreSQL database and set `DATABASE_URL` in the deployment environment. Do not add PostgreSQL as a public Compose service.
2. Set `AUTH_MODE=cloudflare`, then configure the Cloudflare Access team domain, application audience, reviewer email allowlist, public origin, and a generated `APP_ENCRYPTION_KEY`. Keep real secrets out of source control and terminal history.
3. Apply all migrations in lexical/numeric order before starting the containers. Migration `015_openai_usage.sql` adds token usage history. Run the following from a trusted database administration shell with `PG_DSN` set to a libpq-compatible PostgreSQL URL:

   ```sh
   for migration in migrations/*.sql; do
     psql "$PG_DSN" -v ON_ERROR_STOP=1 -f "$migration"
   done
   ```

4. Start and inspect the three services:

   ```sh
   docker compose up --build -d
   docker compose ps
   docker compose logs --tail=100 app worker ui
   ```

5. Configure Cloudflare Tunnel to forward the protected hostname to `http://127.0.0.1:8080`. Configure an Access allow policy for the reviewer addresses. The UI proxies API requests through the private Compose network and forwards the Access assertion to FastAPI.

The app and worker use `restart: unless-stopped`. The UI waits for app readiness; the worker also waits for the app to verify database readiness. Restarting containers does not remove PostgreSQL records or the named media volume.

## Health checks

Run `docker compose ps` and confirm the UI, app, and worker show `healthy`. The API readiness route checks PostgreSQL; Nginx checks its local UI listener; the worker heartbeat detects a stopped or stalled main loop. Docker restarts exited containers according to the restart policy. Review logs with `docker compose logs -f app worker ui`.

## Coordinated backup

For a consistent recovery point, stop the app and worker before backing up PostgreSQL and media. Keep the database dump, media archive, and `APP_ENCRYPTION_KEY` backup together in encrypted off-host storage.

```sh
docker compose stop app worker
pg_dump --format=custom --no-owner "$PG_DSN" > receipt-inbox.dump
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
pg_restore --clean --if-exists --no-owner --dbname "$PG_DSN" receipt-inbox.dump
docker run --rm \
  -v receipt_inbox_media:/data \
  -v "$PWD/backups:/backup:ro" \
  alpine:3.20 sh -c 'tar -xzf /backup/receipt-inbox-media.tar.gz -C /data'
docker compose up -d app worker ui
docker compose ps
```

For a restore test or a separate environment, create a fresh named media volume first and substitute its name in the command. Do not merge an archive into a non-empty volume unless that is intentional.
