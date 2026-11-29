#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config="$root/config/bridge.yaml"
data="${ZENOH_BRIDGE_DATA_DIR:-$root/runtime}"
port_args=()
while (($#)); do
  case "$1" in
    --config) config="${2:?--config requires a ROS parameter YAML path}"; shift 2 ;;
    --data-dir) data="${2:?--data-dir requires a directory}"; shift 2 ;;
    --port)
      port="${2:?--port requires a TCP port}"
      [[ "$port" =~ ^[1-9][0-9]{0,4}$ ]] && ((port <= 65535)) || { echo 'Expected port 1..65535' >&2; exit 2; }
      port_args=(-p "api_port:=$port"); shift 2 ;;
    -h|--help) echo 'Usage: run_standalone.sh [--config ROS_PARAMS.yaml] [--data-dir DIR] [--port PORT]'; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
[[ -x "$root/build/zenoh_bridge_node" ]] || { echo 'Build first: cmake -S . -B build && cmake --build build' >&2; exit 1; }
[[ -r "$config" && -f "$config" ]] || { echo "Cannot read ROS parameter file: $config" >&2; exit 1; }
mkdir -p "$data"
export ZENOH_BRIDGE_DATA_DIR="$(cd "$data" && pwd -P)"
export ROS_AUTOMATIC_DISCOVERY_RANGE="${ROS_AUTOMATIC_DISCOVERY_RANGE:-LOCALHOST}"
exec "$root/build/zenoh_bridge_node" --ros-args --params-file "$config" \
  -p "rules_file:=$ZENOH_BRIDGE_DATA_DIR/routes.yaml" \
  -p "session_override_file:=$ZENOH_BRIDGE_DATA_DIR/session_override.json" "${port_args[@]}"
