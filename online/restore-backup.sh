#!/bin/sh
# Lists the daily backups and brings back the one you pick. What's there now is backed up first.
set -eu
cd "$(dirname "$0")"
docker compose stop web worker backup
trap 'docker compose up --detach --wait' EXIT
docker compose run --rm --no-deps backup python -m app.storage.backup choose /saved/backups
