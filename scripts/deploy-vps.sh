#!/usr/bin/env bash
set -Eeuo pipefail

deploy_path=${1:?usage: deploy-vps.sh DEPLOY_PATH IMAGE_TAG COMPOSE_FILE}
new_tag=${2:?usage: deploy-vps.sh DEPLOY_PATH IMAGE_TAG COMPOSE_FILE}
incoming_compose=${3:?usage: deploy-vps.sh DEPLOY_PATH IMAGE_TAG COMPOSE_FILE}
[[ -f "$incoming_compose" ]] || { echo "Missing incoming Compose file: $incoming_compose" >&2; exit 1; }
[[ -f "$deploy_path/.env" ]] || { echo "Missing production .env in $deploy_path" >&2; exit 1; }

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
for attempt in $(seq 1 36); do
  healthy=true
  for service in db app worker ui; do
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
