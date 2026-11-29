"""Exercise the public launcher and HTTP panel using a private loopback session."""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

from bridge_smoke import eventually, local_api, session, stage_node


def run(binary, root):
    repo = Path(__file__).resolve().parents[1]
    stage_node(binary, root, "#!/bin/sh\n"
               "[ \"$1\" = status ] && echo '{\"ok\":true,\"active\":false}'\n")
    shutil.copytree(repo / "ui", root / "ui")
    shutil.copytree(repo / "config", root / "config")
    launcher = root / "scripts/run_standalone.sh"
    shutil.copy2(repo / "scripts/run_standalone.sh", launcher)
    data = root / "state"
    data.mkdir()
    (data / "session_override.json").write_text(json.dumps(session("ba", 0)))
    env = dict(os.environ, ROS_HOME=str(root), ROS_AUTOMATIC_DISCOVERY_RANGE="OFF")
    for args in (["--port", "NaN"], ["--config", str(root / "missing.yaml")]):
        assert subprocess.run([launcher, *args], env=env, capture_output=True).returncode != 0

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    api = local_api(port, 3)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    with (root / "node.log").open("w+") as log:
        proc = subprocess.Popen([launcher, "--port", str(port), "--data-dir", data], env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            def ready():
                assert proc.poll() is None, (root / "node.log").read_text()
                try:
                    return api("health")["local_agent_id"] == "robot1"
                except urllib.error.URLError:
                    return False
            eventually(ready)
            for path, asset in [("/", "index.html"), ("/app.js", "app.js"),
                                ("/style.css", "style.css"), ("/zenoh-icon.png", "zenoh-icon.png")]:
                with opener.open(base + path, timeout=3) as response:
                    assert response.read() == (repo / "ui" / asset).read_bytes()
            with opener.open(base + "/api/zenoh/stream?key_expr=robot1/heartbeat", timeout=5) as stream:
                assert stream.headers.get_content_type() == "text/event-stream"
                for line in stream:
                    if line.startswith(b"data: "):
                        assert json.loads(line[6:])["key_expr"] == "robot1/heartbeat"
                        break
                else:
                    raise AssertionError("SSE stream closed before heartbeat")
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
                proc.wait(timeout=8)
    print("PASS: standalone CLI validation, assets, JSON API and SSE")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
