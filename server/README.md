# TAP server

Run each command from the repository root with Python 3.9+ and Pillow.

| Task | Command |
| --- | --- |
| Start the loopback server | `python3 -m server.run --reloc mock --start lab --port 8780` |
| Run unit tests | `python3 -m unittest discover -s tap_policy -p "test_*.py" -v` |
| Benchmark closed-loop navigation | `python3 -m server.bench` |
| Benchmark visual relocalization | `python3 -m server.reloc_bench --mode mock --ablate --live-loop` |

These entry points call the existing [tap_policy](../tap_policy/) modules directly. The thin Go2 client posts JPEGs and optional odometry to the HTTP server. GPT or Codex can compare the image with a reference atlas to estimate pose. The planner uses A* on a 5 cm third-floor grid and a 1 m campus grid. The policy returns a body-relative step and streams pose over WebSocket at `/go2_odom`.

Mock benchmarks use synthetic poses. Use `--mode codex` for a configured visual benchmark with approved images. Check server status at [GET /health](http://127.0.0.1:8780/health).

[TwinBridge](../TwinBridge/README.md) independently supplies read-only Go2 telemetry, camera frames and 3D LiDAR. The browser can connect to either service. See [deployment](../deploy/) for tunnels and [the guide](guide.md) for API details.
