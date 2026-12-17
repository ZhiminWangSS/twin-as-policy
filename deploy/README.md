# TAP deployment

Run commands from the repository root. All ports below are on loopback.

| Service | Mac | A100-2 | Go2 |
| --- | ---: | ---: | ---: |
| tap-console | 8000 | 18000 | — |
| tap-policy | 8780 | 8780 | 8780 via SSH |
| tap-bridge | 8765 | 18765 | — |
| tap-preview | 8766 | 28766 | — |
| tap-link SSH | — | 28722 | 22 |
| Camera snapshot | — | — | 8090 |

| Environment | Quickstart |
| --- | --- |
| A100-2, update a Git checkout of main | `deploy/a100-2/deploy.sh` |
| Mac, forward A100-2 services | `deploy/mac/connect_a100.sh` |
| Mac, host TAP locally instead | `deploy/mac/run_server.sh --go2-host go2` |
| Go2, after connecting policy port 8780 | `deploy/go2/run_thin_client.sh --steps 5` |

## A100-2

Use a regular checkout with this version of TAP, Python 3.9+, Pillow, Node.js 20+, npm and a systemd user session. Keep the existing [tap-link](go2/) SSH configuration. The former release directory is a runtime snapshot. Use a separate Git checkout for updates.

- Preview all four units with `python3 deploy/a100-2/services.py --repo "$PWD" --reloc mock --start lab --dry-run`.
- Install or restart the current checkout with `python3 deploy/a100-2/services.py`. The updater also accepts `--reloc mock|codex|gpt` and `--start WAYPOINT`. Configure Codex or `OPENAI_API_KEY` in the user service environment before selecting a remote model.
- Check services with `python3 deploy/a100-2/verify.py`. Only `--with-goal` replaces the current goal with `gallery`. An idle bridge can be healthy without a telemetry subscriber.

The installer prepares a separate bridge under `~/.local/share/tap/bridge`, installs locked npm dependencies there and adapts the fixed ports and SSH commands for A100-2. It prefers the existing bundled Node 22 runtime when available. Preview runs in inspection mode. The policy uses the repository's canonical campus pack.

## Mac

Choose one Mac command above. Forwarding opens the [local console](http://127.0.0.1:8000/interactive.html) through the `yxgn-a100-2` SSH alias. Local hosting needs Python and Pillow, starts TAP with Pages access enabled and retries dropped SSH tunnels after three seconds. Use the printed URL if TAP falls back to 8781.

Local options include `--reloc mock|codex|gpt`, `--port`, `--go2-host`, `--go2-port`, `--share-proxy` (7890), `--no-tunnel` and `--no-console`. Ctrl+C stops the launcher and its children.
