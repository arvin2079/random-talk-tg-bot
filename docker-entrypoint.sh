#!/bin/sh
set -eu
echo "running database migrations..."
alembic upgrade head
exec python -m bot.main
