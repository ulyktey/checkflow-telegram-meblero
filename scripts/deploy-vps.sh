#!/usr/bin/env bash
set -Eeuo pipefail

usage='usage: deploy-vps.sh DEPLOY_PATH IMAGE_TAG COMPOSE_FILE MIGRATIONS_DIR'
deploy_path=${1:?$usage}
new_tag=${2:?$usage}
incoming_compose=${3:?$usage}
incoming_migrations=${4:?$usage}
[[ -f "$incoming_compose" ]] || { echo "Missing incoming Compose file: $incoming_compose" >&2; exit 1; }
[[ -d "$incoming_migrations" ]] || { echo "Missing incoming migrations directory: $incoming_migrations" >&2; exit 1; }
[[ -f "$deploy_path/.env" ]] || { echo "Missing production .env in $deploy_path" >&2; exit 1; }

shopt -s nullglob
migration_files=("$incoming_migrations"/*.sql)
(( ${#migration_files[@]} > 0 )) || { echo "No SQL migrations found in $incoming_migrations" >&2; exit 1; }

mkdir -p "$deploy_path"
cd "$deploy_path"

if ! docker compose --env-file .env -f "$incoming_compose" config --quiet; then
  echo "Incoming Compose configuration is invalid" >&2
  exit 1
fi

had_previous_compose=false
if [[ -f compose.yaml ]]; then
  cp compose.yaml .compose.yaml.previous
  had_previous_compose=true
fi
cp "$incoming_compose" compose.yaml.tmp
mv compose.yaml.tmp compose.yaml

previous_tag=""
if [[ -f .deployed-image-tag ]]; then
  previous_tag=$(<.deployed-image-tag)
fi

logout() {
  docker logout ghcr.io >/dev/null 2>&1 || true
}
trap logout EXIT

if ! IMAGE_TAG="$new_tag" docker compose pull; then
  echo "Could not pull image set for $new_tag" >&2
  if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  exit 1
fi

if ! IMAGE_TAG="$new_tag" docker compose up -d db; then
  echo "Could not start PostgreSQL before migration" >&2
  if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  exit 1
fi

db_healthy=false
for attempt in $(seq 1 36); do
  db_container=$(IMAGE_TAG="$new_tag" docker compose ps -q db)
  if [[ -n "$db_container" ]]; then
    db_status=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$db_container")
    if [[ "$db_status" == "healthy" ]]; then
      db_healthy=true
      break
    fi
  fi
  sleep 5
done

if [[ "$db_healthy" != true ]]; then
  echo "PostgreSQL did not become healthy before migration" >&2
  IMAGE_TAG="$new_tag" docker compose logs --tail=40 db >&2 || true
  if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  exit 1
fi

if ! IMAGE_TAG="$new_tag" docker compose exec -T db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
CREATE TABLE IF NOT EXISTS app_schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
SQL
then
  echo "Could not initialize the database migration ledger" >&2
  if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  exit 1
fi

for migration in "${migration_files[@]}"; do
  migration_name=$(basename "$migration")
  migration_version=${migration_name%.sql}
  [[ "$migration_version" =~ ^[0-9]{3}_[a-z0-9_]+$ ]] || {
    echo "Invalid migration filename: $migration_name" >&2
    exit 1
  }
  already_applied=$(IMAGE_TAG="$new_tag" docker compose exec -T db sh -c \
    "psql -At -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c \"SELECT 1 FROM app_schema_migrations WHERE version = '$migration_version'\"")
  if [[ "$already_applied" == "1" ]]; then
    echo "Skipping applied database migration $migration_name"
    continue
  fi

  echo "Applying database migration $migration_name"
  if ! {
    printf 'BEGIN;\n'
    cat "$migration"
    printf "\nINSERT INTO app_schema_migrations (version) VALUES ('%s') ON CONFLICT (version) DO NOTHING;\nCOMMIT;\n" "$migration_version"
  } | IMAGE_TAG="$new_tag" docker compose exec -T db sh -c \
    'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; then
    echo "Database migration failed: $migration_name" >&2
    if [[ "$had_previous_compose" == true ]]; then
      mv .compose.yaml.previous compose.yaml
      [[ -z "$previous_tag" ]] || IMAGE_TAG="$previous_tag" docker compose up -d --no-build || true
    else
      IMAGE_TAG="$new_tag" docker compose down || true
      rm -f compose.yaml
    fi
    exit 1
  fi
done
echo "Database migrations are applied"

if ! IMAGE_TAG="$new_tag" docker compose up -d --no-build --remove-orphans; then
  echo "Compose could not start image set for $new_tag" >&2
  if [[ -n "$previous_tag" ]]; then
    if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
    IMAGE_TAG="$previous_tag" docker compose up -d --no-build
  else
    IMAGE_TAG="$new_tag" docker compose down || true
    if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  fi
  exit 1
fi

healthy=false
health_services=(db app worker ui)
if IMAGE_TAG="$new_tag" docker compose config --services | grep -qx bot; then
  health_services+=(bot)
fi
for attempt in $(seq 1 36); do
  healthy=true
  for service in "${health_services[@]}"; do
    container_id=$(IMAGE_TAG="$new_tag" docker compose ps -q "$service")
    status="missing"
    if [[ -n "$container_id" ]]; then
      status=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$container_id")
    fi
    if [[ "$status" != "healthy" ]]; then
      healthy=false
      break
    fi
  done
  [[ "$healthy" == true ]] && break
  sleep 5
done

if [[ "$healthy" != true ]]; then
  echo "New deployment did not become healthy; recent service status:" >&2
  IMAGE_TAG="$new_tag" docker compose ps >&2 || true
  IMAGE_TAG="$new_tag" docker compose logs --tail=40 app worker ui >&2 || true
  if [[ -n "$previous_tag" ]]; then
    echo "Rolling back to $previous_tag" >&2
    if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
    IMAGE_TAG="$previous_tag" docker compose up -d --no-build
  else
    IMAGE_TAG="$new_tag" docker compose down || true
    if [[ "$had_previous_compose" == true ]]; then mv .compose.yaml.previous compose.yaml; else rm -f compose.yaml; fi
  fi
  exit 1
fi

rm -f .compose.yaml.previous
printf '%s\n' "$new_tag" > .deployed-image-tag.tmp
mv .deployed-image-tag.tmp .deployed-image-tag
echo "Deployment $new_tag is healthy"

# Idempotent repair from cached provider responses; never calls the AI provider.
IMAGE_TAG="$new_tag" docker compose exec -T worker python -m shared.repair_receipt_totals --apply
