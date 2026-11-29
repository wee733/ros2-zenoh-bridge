#!/usr/bin/env bash
set -euo pipefail

adapter="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$adapter/../.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/config" "$stage/scripts" "$root/dist"
# Stage working-tree versions of tracked project files, excluding local build output.
git -C "$root" ls-files -z -- assets src ui |
  tar --directory="$root" --create --file=- --no-recursion --null --files-from=- |
  tar --directory="$stage" --extract --file=-
cp "$adapter"/{manifest.yaml,start.sh} "$stage/"
cp "$adapter"/{config_schema.yaml,default_config.yaml} "$stage/config/"
mkdir -p "$stage/config/caddy"
cp "$adapter/caddy/zenoh_bridge.caddy" "$stage/config/caddy/"
cp "$adapter"/{pre_install.sh,ros_setup.sh} "$root"/scripts/dds_shield.{py,sh} "$stage/scripts/"

name="$(python3 - "$stage" <<'PY'
from pathlib import Path
import sys

import jsonschema
import yaml

stage = Path(sys.argv[1])
manifest = yaml.safe_load((stage / "manifest.yaml").read_text())
schema = yaml.safe_load((stage / "config/config_schema.yaml").read_text())
jsonschema.validate(yaml.safe_load((stage / "config/default_config.yaml").read_text()), schema)
# The store serves the UI under an app-specific mount and routes its API through Caddy.
index = stage / "ui/index.html"
html = index.read_text()
attribute = 'data-api-base="/api"'
if html.count(attribute) != 1:
    raise ValueError("Expected one API base in ui/index.html")
index.write_text(html.replace(attribute, 'data-api-base="/zenoh/api"'))
print(f"{manifest['app_id']}-{manifest['version']}.tar.gz")
PY
)"
archive="$root/dist/$name"
tmp="$(mktemp "$root/dist/.archive.XXXXXXXX")"
trap 'rm -rf "$stage"; rm -f "$tmp"' EXIT
tar --sort=name --mtime="@${SOURCE_DATE_EPOCH:-0}" --owner=0 --group=0 --numeric-owner \
  --exclude='__pycache__' --exclude='*.pyc' -czf "$tmp" -C "$stage" .
chmod 644 "$tmp"
mv "$tmp" "$archive"
echo "$archive"
