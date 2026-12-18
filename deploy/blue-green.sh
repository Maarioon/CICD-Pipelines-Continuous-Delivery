#!/usr/bin/env bash
# Blue/green switch: start the idle colour, wait until healthy, repoint nginx, keep the old one for rollback.
# usage: blue-green.sh <blue|green> <image-ref>
set -euo pipefail
target="${1:?colour}"; image="${2:?image}"
cd "$(dirname "$0")"
other=$([ "$target" = blue ] && echo green || echo blue)

if [ "$target" = green ]; then export IMAGE_GREEN="$image"; else export IMAGE="$image"; fi
docker compose --profile green up -d "$target"

echo "waiting for $target to be healthy"
for _ in $(seq 1 30); do
  state=$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q "$target")" 2>/dev/null || echo starting)
  [ "$state" = healthy ] && break
  sleep 2
done
[ "$state" = healthy ] || { echo "$target never became healthy; leaving $other live" >&2; docker compose stop "$target"; exit 1; }

printf 'upstream app { server %s:8080; }\nserver {\n  listen 80;\n  location / { proxy_pass http://app; }\n}\n' "$target" > active.conf
docker compose exec -T edge nginx -s reload
echo "traffic now on $target ($image). Roll back with: $0 $other <previous-image>"
