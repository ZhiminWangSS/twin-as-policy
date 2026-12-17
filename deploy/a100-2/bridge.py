"""Prepare the A100 shadow bridge outside the teammate checkout."""
import os
from pathlib import Path
import shutil
import subprocess


def adapt(bridge):
    # Keep the browser's forwarded origins, but change server-side listeners.
    ssh = ("['-T','-o'", "['-F',process.env.HOME+'/.ssh/tap-link/config','-T','-o'")
    transport = (bridge / "pilot/transport.mjs").read_text()
    start = transport.index("remote('. /opt/ros/")
    cloud_call = transport[start:transport.index(",line=>", start)]
    changes = {
        "server.mjs": [
            ssh,
            ("?0:8765", "?0:18765"),
            ("new Set([url,", "new Set(['http://127.0.0.1:8765','http://localhost:8765',url,"),
            ("offline?null:bootSync(root,sshArgs)", "null"),
            ("runPython(cameraPayload,true)", "'tap-camera'"),
            ("runPython(payload)", "'tap-reader'"),
        ],
        "pilot.mjs": [
            ("server.listen(8766", "server.listen(28766"),
            ("port:8765", "port:18765"),
            ("ws://127.0.0.1:8765/go2_odom", "ws://127.0.0.1:18765/go2_odom"),
        ],
        "pilot/transport.mjs": [
            ssh,
            (cloud_call, "remote('tap-cloud'"),
            ("p.stdin.end(read('../cloud_reader.py'))", "p.stdin.end()"),
        ],
    }
    for name, replacements in changes.items():
        path = bridge / name
        source = path.read_text()
        for old, new in replacements:
            if old not in source:
                raise SystemExit(f"Review A100 adapter for {name}: missing {old}")
            source = source.replace(old, new)
        path.write_text(source)


def prepare(repo, bridge, node):
    # Only copy tracked files. Do not publish local measurements or credentials.
    files = subprocess.check_output(["git", "ls-files", "-z", "TwinBridge"], cwd=repo)
    for name in os.fsdecode(files).split("\0"):
        if name:
            target = bridge / Path(name).relative_to("TwinBridge")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repo / name, target)
    campus = bridge.parent / "blender_tsinghua_harbor"
    if not campus.is_symlink():
        campus.symlink_to(repo / campus.name)
    elif campus.resolve() != repo / campus.name:
        campus.unlink()
        campus.symlink_to(repo / campus.name)
    adapt(bridge)
    env = dict(os.environ, PATH=f"{node.parent}:{os.environ['PATH']}")
    subprocess.run(["npm", "ci", "--ignore-scripts", "--prefer-offline", "--no-audit"],
                   cwd=bridge, env=env, check=True)
    subprocess.run([node, "scripts/setup.mjs"], cwd=bridge, env=env, check=True)
