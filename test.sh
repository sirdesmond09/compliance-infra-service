#!/bin/sh
set -e

docker compose build api
docker compose run --rm --no-deps api pytest "$@"
