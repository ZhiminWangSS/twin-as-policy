# Twin as Policy (TAP)

[Project site](https://zhiminwangss.github.io/twin-as-policy/) · [Interactive console](https://zhiminwangss.github.io/twin-as-policy/interactive.html)

TAP explores zero-shot Real2Sim2Real navigation on Unitree Go2 at Shenzhen Tsinghua Information Harbor. Camera frames locate the robot in a digital twin. A* plans a route and the policy returns short body-relative steps. Optional odometry tracks motion between visual fixes.

## Start locally

With Python 3.9+ and Pillow, run this from the repository root.

```sh
deploy/mac/run_server.sh --no-tunnel
```

Open the printed console URL to use mock localization. The GitHub Pages console also supports standalone simulation. Live data requires a local service or tunnel.

| Path | Purpose |
| --- | --- |
| [server/](server/) | Start the policy, run tests and benchmark navigation or relocalization. |
| [deploy/](deploy/) | Install A100-2 services, connect from Mac or run the Go2 dry-run client. |
| [tap_policy/](tap_policy/) | Python implementation and original module entry points. |
| [TwinBridge/](TwinBridge/README.md) | Teammate-maintained Go2 telemetry, camera, LiDAR and operator tools. |
| [blender_tsinghua_harbor/](blender_tsinghua_harbor/) | Canonical campus model, calibration and planning grids. |
| [scenes/](scenes/) | Scene reconstruction and alternative assets, including Harbor 360. |
| [index.html](index.html), [interactive.html](interactive.html), [assets/](assets/) | GitHub Pages site and browser console served from the repository root. |

See the [field and API guide](server/guide.md) for map controls, simulated missions, localization settings, hardware boundaries and the HTTP/WebSocket protocol.
