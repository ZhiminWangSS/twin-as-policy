# Twin as Policy (TAP)

[Project site](https://zhiminwangss.github.io/twin-as-policy/) · [Interactive console](https://zhiminwangss.github.io/twin-as-policy/interactive.html)

TAP explores zero-shot Real2Sim2Real navigation on Unitree Go2. A camera frame anchors the robot in a digital twin of Shenzhen Tsinghua Information Harbor. Classical planning produces short body-relative steps. Optional FAST-LIO odometry carries the pose forward between visual fixes.

## Shared maps and console

Use [interactive.html](interactive.html) for planning, simulation and live viewing. The [GitHub Pages console](https://zhiminwangss.github.io/twin-as-policy/interactive.html) runs without a local service. For offline use, serve the checkout from a local static HTTP server. The default orthophoto, floor plan, Three.js r170, Draco decoder and GLB are included. Only the two Amap modes need internet access.

The [canonical campus pack](blender_tsinghua_harbor/) contains both maps, [the GLB](blender_tsinghua_harbor/tsinghua_info_harbor_web.glb) and [the manifest](blender_tsinghua_harbor/campus_manifest.json). The manifest defines ENU metres, GCJ-02 calibration, camera poses and floor connections.

| Map mode | Data and interaction |
| --- | --- |
| 3F 平面 | [navigation.json](blender_tsinghua_harbor/navigation.json), a rotated 780 × 1200 raster at 5 cm. Click light green cells. Walls, furniture, unsupported areas and the 45 cm clearance band are excluded. |
| 园区正射 | [render_ortho_amap.png](blender_tsinghua_harbor/render_ortho_amap.png) spans the manifest's 352.96 m crop. [traversability_grid.json](blender_tsinghua_harbor/traversability_grid.json) covers 353 × 353 cells at 1 m. |
| 高德卫星 | GCJ-02 satellite tiles with RoadNet and an optional ground traversability overlay. |
| 高德矢量 | Vector tiles with the same projection and planner. Configure a Web JS key and security code to enable AMap JS API v2.0 and walking comparisons. |

Choose **设起点**, click a walkable point and then click a destination. Switch maps between clicks to cross floors. Use **室内机位** for the desks, corridor, lift hall or 1F lobby. **手动驾驶** supports WASD, Q/E, the D-pad and `window.TwinTeleop`. Manual controls operate the local model. The live camera panel pauses image requests when collapsed.

| Service | Role |
| --- | --- |
| [TAP Server](tap_policy/) on 8780 | The console subscribes to `/go2_odom`, displays `/api/latest.jpg` and posts the current destination to `/api/goal` after each successful start or goal pick. The selected start changes the preview. TAP uses the localized robot pose for execution. |
| [TwinBridge](TwinBridge/README.md) on 8765 | Read-only `/go2_odom` and `/api/front.jpg`. Use its local page for registration, scans and synthetic replay. |
| [Local operator console](http://127.0.0.1:8766/?mode=shadow) on 8766 | Isolated Shadow rehearsal, LiDAR point clouds and site-only ClientLease/MPC controls. The public simulation map is separate from the private V2 registration data required by hardware. |

Both web pages import [the same projection and routing code](TwinBridge/web/campus-routing.js). Shadow and the public planners share [the raster search](TwinBridge/web/raster.js) and [3F grid transform](TwinBridge/web/floor-grid.js). TAP reads the pack directly. TwinBridge links the 3F file and verifies the six pinned hashes during setup. Run `node TwinBridge/scripts/setup.mjs --maps-only` to prepare the other five web copies and synthetic replay without npm dependencies. Do not edit generated copies.

Run commands from the repository root unless a block changes directories.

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

Open [the local console](http://127.0.0.1:8000/interactive.html) and select **Go2 实时桥接 → TAP Server (:8780)**. Release local keyboard control so the live stream can update the marker. Then run this against the fresh server.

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

Select **Go2 实时桥接 → TwinBridge (:8765)** in the root console. A live subscription starts camera acquisition. A 503 indicates that no fresh frame is available. For a synthetic run, enter `ws://127.0.0.1:8765/replay` in the custom endpoint field. Replay has no camera.

Both services allow the root console at `http://127.0.0.1:8000` and `http://localhost:8000`. To allow the project Pages origin, explicitly start the selected service with `python3 -m tap_policy.server --pages` or `npm start -- --pages` inside TwinBridge. This grants `https://zhiminwangss.github.io` access to the selected camera, plus goal submission for TAP. Browsers may also require local network permission. Use the local console when a browser blocks Pages access to loopback. Keep both services bound to loopback.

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

Both grids use 8-neighbour A* with no diagonal corner cutting and line-of-sight string pulling. Ground cell 0 is open, 1 requires `--allow-stairs` and 2 is blocked. At both endpoints above 4.5 m, TAP transforms ENU into 3F local metres and accepts only codes 4–16. The grid already includes the 45 cm clearance. Indoor goals keep their exact coordinates and use a 5 cm arrival tolerance. Patches have no floor field, so they apply to both rasters and include robot clearance on 3F.

Cross-floor previews join the 3F and ground searches via the manifest lift or permitted stairs. The 1 m raster does not connect the cabin and stair foot to the exterior. When necessary the preview follows the lobby links to `mat` or `lobby`. The policy stops before unverified ground segments such as `mat` to `fork`. Lift changes require operator handoff and a fresh pose. The staircase toggle affects the browser preview. Configure TAP separately with `--allow-stairs`. The 3F asset is marked `simulationOnly`. Resolution describes model sampling, not measured localization accuracy or hardware clearance.
