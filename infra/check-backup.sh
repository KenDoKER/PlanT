#!/bin/sh
# Run inside the PlanT postgres container as the database owner.
set -eu
export PGUSER=plant
archive=$(mktemp /tmp/plant-check.XXXXXXXX)
target="plant_check_$(date +%s)_$$"
trap 'rm -f "$archive"' EXIT
createdb "$target"
trap 'dropdb "$target"; rm -f "$archive"' EXIT
pg_dump -d plant -Fc -f "$archive"
pg_restore --exit-on-error --single-transaction -d "$target" "$archive"
psql -X -v ON_ERROR_STOP=1 -d "$target" -c 'SELECT version_num FROM alembic_version' -c 'SELECT count(*) AS restored_tasks FROM tasks'
