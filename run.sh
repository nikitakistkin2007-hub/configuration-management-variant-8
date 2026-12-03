#!/usr/bin/env sh
exec python3 -B "$(dirname "$0")/src/cli.py" "$@"
