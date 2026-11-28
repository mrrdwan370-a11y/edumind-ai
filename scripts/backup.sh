#!/bin/sh
# Database backup for the docker-compose setup. Schedule daily with cron and copy off the server.
set -e
mkdir -p backups
docker compose exec -T db pg_dump -U edumind edumind | gzip > "backups/edumind-$(date +%Y%m%d-%H%M%S).sql.gz"
ls -1t backups | tail -n +15 | while read f; do rm -f "backups/$f"; done
