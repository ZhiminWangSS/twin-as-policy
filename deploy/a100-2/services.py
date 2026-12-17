"""Install the four loopback-only A100-2 user services."""
import argparse
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from bridge import prepare


def unit(name, port, cwd, command):
    # systemd expands percent specifiers and dollar variables in ExecStart.
    args = shlex.join(map(str, command)).replace("%", "%%").replace("$", "$$")
    return f"""[Unit]
Description=A100-2 TAP {name} (127.0.0.1:{port})

[Service]
WorkingDirectory={str(cwd).replace('%', '%%')}
Environment=GO2_SSH=tap-go2
ExecStart={args}
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true

[Install]
WantedBy=default.target
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--reloc", choices=["mock", "codex", "gpt"], default="mock")
    parser.add_argument("--start", default="lab")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    repo = args.repo.expanduser().resolve()
    if any(c in str(repo) + args.start for c in "\n\r"):
        parser.error("paths and waypoints must be single lines")
    home = Path.home()
    bridge = home / ".local/share/tap/bridge"
    bundled = home / "twin-as-policy-deploy/runtime/node-v22.16.0-linux-x64/bin/node"
    node = bundled if bundled.exists() else Path(shutil.which("node") or "/usr/bin/node")
    python = sys.executable
    services = {
        "tap-console": (18000, repo, [python, "-m", "http.server", "18000", "--bind", "127.0.0.1"]),
        "tap-policy": (8780, repo, [python, "-B", "-m", "server.run", "--host", "127.0.0.1",
                              "--port", "8780", "--reloc", args.reloc, "--start", args.start]),
        "tap-bridge": (18765, bridge, [node, "server.mjs"]),
        "tap-preview": (28766, bridge, [node, "pilot.mjs"]),
    }
    directory = home / ".config/systemd/user"
    units = {directory / f"{name}.service": unit(name, *config)
             for name, config in services.items()}
    if args.dry_run:
        for path, content in units.items():
            print(f"# {path.name}\n{content}")
        return

    for path in units:
        if path.is_symlink() or (path.exists() and "A100-2 TAP" not in path.read_text()):
            raise SystemExit(f"Refusing to replace unrelated unit {path}")
    prepare(repo, bridge, node)
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in units.items():
        path.write_text(content)
    for action in (["daemon-reload"], ["enable", *services], ["restart", *services]):
        subprocess.run(["systemctl", "--user", *action], check=True)


if __name__ == "__main__":
    main()
