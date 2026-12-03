#!/bin/sh
set -eu

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "Usage: $0 OUTPUT_DIRECTORY" >&2
    exit 2
fi

: "${COMPUTER_MCP_TEST_HOST:?Provision the pinned Host fixture and set COMPUTER_MCP_TEST_HOST}"
if [ ! -f "$COMPUTER_MCP_TEST_HOST/verify-package.py" ] ||
   [ ! -x "$COMPUTER_MCP_TEST_HOST/computer-mcp-plugin-smoke" ]; then
    echo "Incomplete Host fixture at $COMPUTER_MCP_TEST_HOST" >&2
    exit 1
fi

plugin_directory=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
host_revision=$(cat "$plugin_directory/.github/computer-mcp-host.sha")
peer_directory=$(mktemp -d "${TMPDIR:-/tmp}/computer-use-smoke.XXXXXXXX")
trap 'rm -rf -- "$peer_directory"' EXIT
peer_directory=$(CDPATH= cd -- "$peer_directory" && pwd -P)
peer="$peer_directory/SkyComputerUseClient"

"$plugin_directory/scripts/test-package.sh" "$1"
cc -Wall -Wextra -Werror "$plugin_directory/tests/fixtures/native_mcp.c" -o "$peer"
python3 "$COMPUTER_MCP_TEST_HOST/verify-package.py" \
    --host-revision "$host_revision" --archive "$1/computer-use.zip" \
    --case "$plugin_directory/tests/fixtures/package-smoke.json" \
    --bind computer-use-client "$peer" >&2
