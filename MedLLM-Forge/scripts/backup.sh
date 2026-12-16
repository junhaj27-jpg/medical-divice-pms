#!/bin/sh
set -eu
docker compose exec -T postgres pg_dump -U forge -Fc forge > "$1"
