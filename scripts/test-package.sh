#!/bin/sh
set -eu
plugin_directory=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
python3 -B -m unittest discover -s "$plugin_directory/tests" -p 'test_*.py' >&2
exec "$plugin_directory/scripts/build-package.sh" "$@"
