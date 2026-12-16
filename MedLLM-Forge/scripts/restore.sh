#!/bin/sh
set -eu
# Restore only to an explicitly selected empty verification database.
[ "${RESTORE_DATABASE:-}" = "forge_restore_test" ] || exit 2
docker compose exec -T postgres createdb -U forge forge_restore_test
docker compose exec -T postgres pg_restore -U forge -d forge_restore_test < "$1"
