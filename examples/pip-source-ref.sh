#!/usr/bin/env sh
# Run after installing Docs Search. Only the pinned public changelog is fetched.
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
root="$tmp/NEWS.rst"
curl -fsSL https://raw.githubusercontent.com/pypa/pip/5fe4ea4f24cd9756316a4b5ef05daa15d84f7d0c/NEWS.rst -o "$root"
hits=$(mcp-server-docs-search search 2.0rc1 --root "$root" -k 1 --source-refs --format json)
ref=$(printf '%s\n' "$hits" | python3 -c 'import json,sys; print(json.load(sys.stdin)["hits"][0]["source_ref"])')
printf '\nHeading only (pip 26.0.1):\n'
mcp-server-docs-search read NEWS.rst --root "$root" --heading "Bug Fixes" | sed -n '1,5p'
printf '\nExact search hit (pip 26.0, line 49):\n'
mcp-server-docs-search read NEWS.rst --root "$root" --source-ref "$ref" | sed -n '1,6p'
