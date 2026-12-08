#!/bin/sh
set -e

docker compose build api
docker compose run --rm --no-deps api sh -c "python manage.py makemigrations --settings=settings.test && pytest $*"
