#!/bin/sh
set -e

echo "Building images..."
docker compose build

echo "Starting database and redis..."
docker compose up -d --wait db redis

echo "Running migrations and seeding plans..."
docker compose run --rm api sh -c "python manage.py makemigrations --noinput && python manage.py migrate --noinput && python manage.py seed_plans"

echo "Running tests..."
if docker compose run --rm --no-deps api sh -c "python manage.py makemigrations --settings=settings.test && pytest"; then
    echo "Tests passed! Starting all services..."
    docker compose up
else
    echo "Tests failed! Please fix the issues before starting the services."
    exit 1
fi
