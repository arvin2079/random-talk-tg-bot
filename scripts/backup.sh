#!/bin/sh
# Daily compressed pg_dump with retention. Runs inside the `backup` compose service.
set -eu
KEEP="${BACKUP_KEEP_DAYS:-14}"
while true; do
  ts="$(date -u +%Y%m%d-%H%M%S)"
  file="/backups/${BACKUP_PREFIX:-gapquiz}-${ts}.dump"
  if pg_dump --format=custom --compress=9 --file="${file}.tmp"; then
    mv "${file}.tmp" "${file}"
    echo "backup ok: ${file}"
  else
    rm -f "${file}.tmp"
    echo "backup FAILED" >&2
  fi
  find /backups -name "${BACKUP_PREFIX:-gapquiz}-*.dump" -mtime "+${KEEP}" -delete
  sleep 86400
done
