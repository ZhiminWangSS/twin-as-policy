# Twin as Policy (TAP)

[Project site](https://zhiminwangss.github.io/twin-as-policy/) · [Interactive console](https://zhiminwangss.github.io/twin-as-policy/interactive.html)

TAP explores zero-shot Real2Sim2Real navigation on Unitree Go2. A camera frame anchors the robot in a digital twin of Shenzhen Tsinghua Information Harbor. Classical planning produces short body-relative steps. Optional FAST-LIO odometry carries the pose forward between visual fixes.

| Layer | Responsibility | Local entry point |
| --- | --- | --- |
| [index.html](index.html) and [interactive.html](interactive.html) | Research overview, Amap and 3D twin, route preview and live Go2 marker | Static HTTP on 8000 |
| [blender_tsinghua_harbor/](blender_tsinghua_harbor/) | Blender reconstruction, calibrated GCJ-02 projection, 124 waypoints, 130 edges, 353 × 353 ground grid at 1 m resolution | Read-only assets |
| [TwinBridge/](TwinBridge/README.md) | XiaoPeng's read-only FAST-LIO, camera and mapping service, plus a separate Shadow and CasADi MPC operator | 8765 and 8766 |
| [tap_policy/](tap_policy/) | Single-robot session, visual anchors, grid and graph planning, REST, pose WebSocket and standalone edge client | 8780 |

Run commands from the repository root unless a block changes directories. TAP reads the campus JSON files directly and keeps patches in memory. TwinBridge setup checks asset hashes. Keep generated edits and experiments outside both source directories.

## Quickstart for researchers

Use Python 3.9+ with Pillow on the policy host. Python's standard library handles HTTP, WebSockets and OpenAI requests. Pillow validates JPEGs and converts the supplied POV render for simulation. The edge script needs only Python's standard library.

```sh
python3 -c 'from PIL import Image; print(Image.__version__)'
# Only if Pillow is missing on the server
# python3 -m pip install Pillow
python3 -m unittest discover -s tap_policy -p 'test_*.py' -v
python3 -m tap_policy.mock_go2_loop --steps 8
python3 -m tap_policy.mock_go2_loop --pure-image --steps 8
python3 -m tap_policy.mock_go2_loop --goal 'gate view' --steps 70
```

Each demo starts a temporary HTTP server, converts [the Go2 render](blender_tsinghua_harbor/render_go2_pov.png) to JPEG, posts a goal and integrates returned steps until arrival. The short walk starts at `Go2` and travels about 15 m west. The render stays fixed. Pure-image simulation injects synthetic ground truth into the in-process mock. Dual-rate simulation sends synthetic odometry. On restricted runners that deny loopback binds, the tests and temporary demo use connected socket pairs for the same HTTP and WebSocket handlers.

### Watch a mission in the console

Start the following commands in separate terminals.

```sh
python3 -m tap_policy.server --host 127.0.0.1 --port 8780 --reloc mock
```

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open [the local console](http://127.0.0.1:8000/interactive.html), open the Go2 WebSocket dialog, and connect to `ws://127.0.0.1:8780/go2_odom`. Release local keyboard control so the live stream can update the marker. Then run this against the fresh server.

```sh
python3 -m tap_policy.mock_go2_loop --server http://127.0.0.1:8780 --steps 8 --interval 1
```

The server retains the last pose, goal and patches. Restart it for an independent simulation. The standalone mock echoes its initial waypoint or current estimate. Reposting a static image without odometry will hold that pose.

### Visual localization

Set `OPENAI_API_KEY` securely on the policy host and run the following in place of the mock server. Choose `--start lab` for the third-floor prior or leave the default `Go2` for the plaza. The initial yaw hint is zero.

```sh
python3 -m tap_policy.server --reloc gpt --model gpt-6.3-astra --start lab \
  --reloc-interval-s 10 --reloc-interval-m 5
```

GPT mode sends JPEGs, frame source, pose hints and nearby campus geometry to the [OpenAI Responses API](https://developers.openai.com/api/docs/guides/images-vision) using [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs). Only use approved imagery. The mock runs offline. A missing key prevents GPT startup. Invalid fixes, confidence below 0.5 or localization failures return a stop command. Model confidence is an experimental filter.

- **Pure image** uploads a JPEG for every decision. Each step waits for a visual fix.
- **Dual rate** includes body odometry. The first frame establishes `W_T_O = W_T_B(t_k) · inverse(O_T_B(t_k))`. Every subsequent sample uses `W_T_B(t) = W_T_O · O_T_B(t)`. The first of elapsed time or accumulated travel triggers a refresh. GPT refresh runs in the background and is applied to its original sample on a subsequent step. Mock refresh is synchronous. Use increasing sample timestamps and stop/resume after a FAST-LIO restart.

## Quickstart for XiaoPeng and Go2 operators

[TwinBridge setup](TwinBridge/README.md) requires Node.js 20+ and its own dependencies. For an offline replay in the [bridge console](http://127.0.0.1:8765/) use the following.

```sh
cd TwinBridge
npm ci
npm run setup
npm run offline
```

Offline replay uses `ws://127.0.0.1:8765/replay`. The live camera and odometry HTTP routes require the field service. On a calibrated deployment host with the trusted SSH alias configured, replace the offline process with the following.

```sh
cd TwinBridge
GO2_SSH=yxgn-go2 npm start
```

Keep the local TwinBridge console connected to its live `/go2_odom` stream. The bridge starts camera acquisition for local WebSocket subscribers. Wait for a fresh frame before requesting `/api/front.jpg`. A 503 indicates that the live input is unavailable. TwinBridge only accepts trusted origins for its own WebSocket. Use its own console for direct 8765 viewing and the root console for TAP on 8780.

With the TAP service also running on this host, post a goal and try a read-only pass.

```sh
curl -sS http://127.0.0.1:8780/api/goal -H 'Content-Type: application/json' -d '{"node":"gate view"}'
python3 tap_policy/go2_thin_client.py --dry-run --steps 5 --interval 1 \
  --image-url http://127.0.0.1:8765/api/front.jpg \
  --odom-url http://127.0.0.1:8765/api/odom
```

The client selects TwinBridge's `leveled_body`, which includes its 0.295 m sensor correction. A plain odometry server may supply `{x,y,z,yaw,stamp}` directly. Omit `--odom-url` for image-only decisions. The TAP service is unauthenticated. Keep it on loopback and use a trusted tunnel for another host.

To use the onboard panorama on `yxgn-go2` (100.64.43.56), copy just the client and forward the policy host's port over SSH. Run from the policy host with the trusted alias.

```sh
scp tap_policy/go2_thin_client.py yxgn-go2:/tmp/go2_thin_client.py
ssh -o ExitOnForwardFailure=yes -R 127.0.0.1:8780:127.0.0.1:8780 yxgn-go2 \
  'python3 /tmp/go2_thin_client.py --image-path /dev/shm/orbvi_live/pano.jpg --dry-run --steps 5'
```

For the independent operator interface, run `cd TwinBridge && node pilot.mjs` in a separate terminal and open [Shadow](http://127.0.0.1:8766/?mode=shadow). Follow the [field prerequisites](TwinBridge/README.md). Port 8766 has no HTTP motion endpoint.

**Execution boundary.** The default is dry-run. `--live --executor MODULE` requires an installed site adapter and refuses mock localization. The adapter must implement blocking `move_to(dx, dy, dtheta)` returning `True` on completion, and `stop()`. The client caps translation at 2.5 m and yaw at 0.75 rad. It requires a changing file timestamp or `X-Frame-Time` in live mode. Ctrl+C requests a local adapter stop and posts `/api/stop`. The server pause affects subsequent decisions and cannot interrupt a running hardware command. The site operator or `astra_go2` adapter owns independent obstacle checks, watchdog, motion authorization, remote takeover and emergency stop. No hardware adapter ships here.

## Policy API

ENU uses east, north and up in metres. Yaw is in radians, positive counterclockwise from east. Body commands use forward X and left Y in the frame at the start of the step. GCJ-02 matches the manifest's zoom-18 Amap tile origin and 0.5515 m/px calibration.

| Method and path | Request or result |
| --- | --- |
| `GET /health` | Localization mode, pause state, goal and patch count |
| `POST /api/goal` | One of `{"node":"gate view"}`, `{"x":-1,"y":45,"z":0}`, `{"lng":113.9471,"lat":22.553,"z":0}`. Coordinate goals default to ground level. |
| `POST /api/step` | JSON `{"image_b64":"…","odom":{"x":0,"y":0,"z":0,"yaw":0,"stamp":1},"frame_source":"front"}`. Odom and source are optional. Raw JPEG or multipart field `image` also accept JSON in `X-Odom`. Maximum body 12 MiB. |
| `GET /api/latest.jpg` | Last valid uploaded JPEG, or 404 before the first frame |
| `POST /api/patch_obstacle` | `{"e":7,"n":45,"radius_m":0.65,"label":"cart"}` blocks touched cells until cleared. Next step replans. |
| `POST /api/clear_patches` | Restore the original in-memory grid |
| `POST /api/stop`, `POST /api/resume` | Latch or release pause. Retain goal and invalidate the old anchor. |
| `WS /go2_odom` | One text JSON object `{x,y,z,yaw,lng,lat}` per accepted pose |

The [wire types](tap_policy/protocol.py) define `move_to`, `arrived` and `stop` responses. Each includes `dx`, `dy`, `dtheta`, `step_m`, `reason`, `mode`, `twin_pose`, `gcj02`, `remaining_m`, `relocalized`, `reloc_confidence` and `path_preview_enu` (arrays of XYZ triples). A blocked ground click snaps to the nearest walkable cell. The path preview shows the selected endpoint.

Ground routing uses 8-neighbour A* with corner checks and line-of-sight simplification. Cell 0 is open, 1 requires `--allow-stairs`, and 2 is blocked. A blocked robot position stops the policy. Upper-floor and cross-floor routes use the weighted waypoint graph with reversible links. The BVH grid covers ground level only. Some graph links, including `mat` to `fork`, cross blocked ground cells. A graph preview can include these links, but the policy stops before commanding a conflicting segment. Upstairs it checks the next segment against the manifest edges. A lift change requires handoff and a fresh pose on the other floor. The campus model and its clearance estimates are research approximations. Verify indoor geometry, stairs, dynamic obstacles and the execution environment separately before field use.
