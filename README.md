# ROS 2 Zenoh Bridge

[![ROS 2](https://img.shields.io/badge/ROS%202-Jazzy-22314E?logo=ros&logoColor=white)](https://docs.ros.org/en/jazzy/)
[![Eclipse Zenoh](https://img.shields.io/badge/Eclipse%20Zenoh-1.8-4B32C3)](https://zenoh.io/)
[![C++17](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org/)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

A lightweight, high-performance **C++17 dynamic ROS 2 ↔ Eclipse Zenoh 1.8 bridge** with a built-in Web UI, live topic routing, per-topic rate/bandwidth shaping, multi-agent remote management, and an optional `nftables` DDS firewall.

## Highlights

- **Zero-Transcode CDR Passthrough**: Uses `rclcpp::GenericSubscription` and `GenericPublisher` to forward raw serialized CDR payloads directly over Zenoh.
- **Hot-Reload Routing & Flow Control**: Configure per-topic egress and wildcard ingress rules live via the Web UI or HTTP API with frequency (`max_freq`), bandwidth (`max_kbps`), QoS, priority, and subscriber-driven `on_demand` gating.
- **Built-in Web Console & Zenoh Lab**: Inspect discovered local topics, peers, active links/transports, liveliness tokens, AdminSpace (`@/**`), and edit full Zenoh 1.8 JSON5 session configs directly in the browser.
- **Multi-Agent Remote Management**: Discover swarm peers automatically, export/import versioned configurations, and push route or session updates remotely over Zenoh queryables.
- **Optional DDS Shield**: Filter non-loopback DDS UDP port ranges via Linux `nftables` to prevent cross-robot DDS multicast leaks.

## Architecture

```mermaid
flowchart LR
    subgraph Local["Local ROS 2 Domain"]
        Pub["ROS 2 Publishers"]
        Sub["ROS 2 Subscribers"]
    end

    subgraph Bridge["ros2-zenoh-bridge (C++17)"]
        GS["GenericSubscription<br/>(Rate / Bandwidth / On-Demand)"]
        GP["GenericPublisher<br/>(Typed Remap)"]
        HTTP["Local HTTP API + SSE<br/>127.0.0.1:17447"]
        UI["Built-in Web UI"]
        Shield["Optional DDS Shield<br/>(nftables)"]
    end

    Net(("Eclipse Zenoh 1.8<br/>Peer / Router Network"))

    Pub --> GS --> Net
    Net --> GP --> Sub
    UI <--> HTTP <--> GS
    HTTP <--> GP
    HTTP -.-> Shield
```

## Supported Platforms

| Platform | OS | ROS 2 | Eclipse Zenoh |
| --- | --- | --- | --- |
| Linux `x86_64` / `aarch64` | Ubuntu 24.04 | Jazzy (Fast DDS) | 1.8.0 (C & C++) |

> [!NOTE]
> The optional DDS Shield requires Linux `nftables` and network namespace firewall privileges. It is disabled by default.

## Quick Start

### 1. Install dependencies

```bash
sudo apt update
sudo apt install -y build-essential cmake curl unzip \
  libyaml-cpp-dev nlohmann-json3-dev ros-jazzy-rclcpp
source /opt/ros/jazzy/setup.bash
```

If Zenoh 1.8 C/C++ libraries are not already provided in your environment (e.g. via `zenoh_cpp_vendor`), fetch the official standalone binaries:

```bash
sdk="$HOME/.local/opt/zenoh-1.8.0"
mkdir -p "$sdk"
curl -fL "https://github.com/eclipse-zenoh/zenoh-c/releases/download/1.8.0/zenoh-c-1.8.0-$(uname -m)-unknown-linux-gnu-standalone.zip" -o "$sdk/c.zip"
curl -fL "https://github.com/eclipse-zenoh/zenoh-cpp/releases/download/1.8.0/zenohcpp-1.8.0-standalone.zip" -o "$sdk/cpp.zip"
unzip -oq "$sdk/c.zip" -d "$sdk/c"
unzip -oq "$sdk/cpp.zip" -d "$sdk/cpp"
export CMAKE_PREFIX_PATH="$sdk/c:$sdk/cpp:${CMAKE_PREFIX_PATH:-}"
```

### 2. Build and run

```bash
git clone https://github.com/wee733/ros2-zenoh-bridge.git
cd ros2-zenoh-bridge
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel "$(nproc)"
./scripts/run_standalone.sh --config config/bridge.yaml --port 17447
```

Open **http://127.0.0.1:17447/** in your browser, or verify from the terminal:

```bash
curl -fsS http://127.0.0.1:17447/api/health
curl -fsS http://127.0.0.1:17447/api/local/topics
```

> [!TIP]
> Assign a unique `agent_id` per machine in `config/bridge.yaml` and source any custom message workspaces before launching. For multiple instances on one host, pass a separate `--data-dir <dir>` to each process.

## Routing & Message Contracts

The bridge starts with the `empty` preset (no topics forwarded). To test with `std_msgs/msg/String`, copy [config/routes.example.yaml](config/routes.example.yaml) into your data directory as `routes.yaml`, or add rules live in the Web UI. For subscriber-driven H.264 video forwarding, see [docs/video-routing.md](docs/video-routing.md).

| Interface | Direction | Contract |
| --- | --- | --- |
| ROS topic → `<domain_prefix>/data/<agent_id>/<topic>` | Egress | Serialized CDR payload per Zenoh sample (`domain_prefix` defaults to `swarm`). Override key via `zenoh_key`; `qos: auto` matches local publishers. |
| Zenoh key pattern → `/<source_agent>/<topic>` | Ingress | Creates a typed ROS publisher using sender metadata. Customize output namespace via `remap_prefix`. Self-originated traffic is ignored by default. |
| Flow limits | Both | `max_freq` defaults to `30 Hz`, history depth `10`. `max_kbps` caps egress in KB/s (`<= 0` = unlimited). `on_demand` publishes only when subscribers exist. |
| `<agent_id>/heartbeat`, `<agent_id>/comm_status` | Zenoh JSON | 2 Hz presence and neighbor telemetry with Unix millisecond timestamps. |
| `<agent_id>/telemetry/**` | SSE | Forwards JSON payloads with original Zenoh key expressions. |

## HTTP API & SSE

All endpoints are served under `http://127.0.0.1:17447/api`. Target-aware endpoints accept `agent_id` to inspect or configure remote peers.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health`, `/status`, `/agents`, `/local/topics` | Bridge health, peer list, discovered ROS topics/types/QoS |
| `GET`, `POST` | `/rules` | Read or replace egress/ingress rules (`{"egress":[...],"ingress":[...],"save":true}`) |
| `POST` | `/preset`, `/bridge/settings` | Apply a preset or patch bridge settings |
| `GET`, `POST` | `/dds_shield` | Read or update local DDS Shield policy (`enabled`, `scope`, `domains`) |
| `GET`, `POST` | `/logs`, `/logs/clear` | Read or clear recent log entries |
| `GET`, `POST` | `/config/export`, `/config/import` | Versioned JSON export/import (`routes`, `bridge_settings`, `session_override`) |
| `GET`, `POST` | `/zenoh/info`, `/zenoh/default_config`, `/zenoh/validate_config`, `/zenoh/session` | Inspect links/transports, validate JSON5, and hot-update Zenoh session config |
| `POST` | `/zenoh/put`, `/zenoh/delete`, `/zenoh/get`, `/zenoh/scout` | Ad-hoc Zenoh operations and active scouting |
| `GET`, `POST` | `/zenoh/liveliness/{tokens,get,declare,undeclare}` | Inspect and manage liveliness tokens |
| `GET`, `POST` | `/zenoh/sniff`, `/zenoh/sniff/{start,stop,clear}` | Live key-expression sniffer |
| `GET` | `/zenoh/stream?key_expr=...` | Server-Sent Events stream for heartbeat, `comm_status`, or telemetry |

```bash
curl -N 'http://127.0.0.1:17447/api/zenoh/stream?key_expr=*/heartbeat,*/comm_status'
```

> [!WARNING]
> Keep the management API bound to loopback (`127.0.0.1`) or behind an authenticated reverse proxy. Enabled DDS Shield rules persist across process restarts—disable the shield before moving or removing a data directory. See [docs/dds-shield.md](docs/dds-shield.md).

## Development & Testing

See [docs/development.md](docs/development.md) for the full unit, integration, and UI test commands.

## License

Distributed under the [Apache License 2.0](LICENSE). See [assets/NOTICE.md](assets/NOTICE.md) for upstream icon attribution.
