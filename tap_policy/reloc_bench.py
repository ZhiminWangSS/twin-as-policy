"""Walkthrough benchmark. GT is a route interpolation, yaw is travel bearing.
Mock is an oracle for testing the harness, not a visual accuracy measurement.
"""
import argparse
import json
import math
import time
from dataclasses import asdict
from pathlib import Path

from .closed_loop_bench import Client, check
from .mock_go2_loop import advance, local_service
from .policy import Policy
from .protocol import Pose, wrap
from .ref_atlas import reference_jpegs
from .relocalizer import CodexAstraRelocalizer, MockRelocalizer, RelocError
from .world import CAMPUS, World

FRAMES = CAMPUS / "work/indoor_frames"
CASES = (
    ("3F_lab", 456, FRAMES / "456.jpg"),
    ("3F_corridor", 54, FRAMES / "054.jpg"),
    ("3F_lift_landing", 68, FRAMES / "068.jpg"),
    ("1F_lobby", 390, FRAMES / "390.jpg"),
    ("outdoor_plaza", 161, CAMPUS / "real_video_frames/frame_23_02m41s.jpg"),
    ("outdoor_gate", 240, CAMPUS / "real_video_frames/frame_34_04m00s.jpg"),
)


def truth(world, seconds):
    # graph() in reconstruct_tsinghua_harbor.py exports rotated ENU nodes.
    # At an exact waypoint use the outgoing leg (including repeated names).
    route = world.navigation["walkthrough"]
    for start, end in zip(route, route[1:]):
        t, u = start["video_s"], end["video_s"]
        if t <= seconds < u:
            a, b = (world.nodes[item["node"]] for item in (start, end))
            xyz = [x+(y-x)*(seconds-t)/(u-t) for x, y in zip(a, b)]
            if seconds == 161:
                xyz[2] = 0.  # pavement, ignore the Go2 marker's 1 cm offset
            return Pose(*xyz, math.atan2(b[1]-a[1], b[0]-a[0]))
    raise ValueError("outside walkthrough")


def floor(z):
    return min((0., .42, 8.82), key=lambda level: abs(z-level))


def evaluate(world, model, case, atlas):
    name, seconds, path = case
    gt = truth(world, seconds)
    hint = Pose(gt.x+(10 if name.startswith("outdoor") else 3.5), gt.y, gt.z,
                wrap(gt.yaw+math.radians(35)))
    row = dict(case=name, use_atlas=atlas, frame=str(path.relative_to(CAMPUS)), video_s=seconds,
               gt=asdict(gt), hint=asdict(hint), hint_err_m=math.dist(gt.xyz, hint.xyz))
    jpeg = path.read_bytes()
    if atlas:
        check(reference_jpegs(world, hint), "reference atlas unavailable")
    if isinstance(model, MockRelocalizer):
        model.ground_truth = gt
    start = time.perf_counter()
    try:
        pred = model.relocalize(jpeg, hint, world)
    except RelocError as exc:
        return dict(row, latency_s=time.perf_counter()-start, error=str(exc), note=str(exc),
                    floor_ok=False, pred_err_2d_m=None, pred_err_3d_m=None,
                    yaw_err_deg=None, confidence=None)
    return dict(row, latency_s=time.perf_counter()-start, prediction=asdict(pred),
                floor_ok=floor(pred.z) == floor(gt.z) and abs(pred.z-gt.z) < 1.,
                pred_err_2d_m=math.dist(gt.xyz[:2], pred.xyz[:2]),
                pred_err_3d_m=math.dist(gt.xyz, pred.xyz),
                yaw_err_deg=abs(math.degrees(wrap(pred.yaw-gt.yaw))),
                confidence=pred.confidence, note=pred.note)


def live_loop(model):
    """Short command-driven 3F corridor approach. Hold still for the second exposure."""
    mock = isinstance(model, MockRelocalizer)
    if mock:
        model.background_refresh = True
    policy = Policy(model, start="suite door", reloc_interval_m=2., reloc_interval_s=600)
    world = policy.world
    frames = [(truth(world, t), t) for t in range(52, 68, 2)]
    pose = frames[0][0]
    events = []
    with local_service(policy) as service:
        api = Client(*service)
        api.post("goal", node="lift landing")
        for phase in ("bootstrap", "odom", "drift", "refresh"):
            _, second = min(frames, key=lambda pair: math.dist(pose.xyz, pair[0].xyz))
            jpeg = (FRAMES / f"{second:03}.jpg").read_bytes()
            if mock:
                model.ground_truth = pose
            bias = -2.5 if phase in ("drift", "refresh") else 0.
            odom = Pose(pose.x, pose.y+bias, pose.z, pose.yaw)
            if phase == "refresh":
                # Wait on the submitted job, then let /step apply it normally.
                check(policy.pending is not None, "no background request")
                policy.pending[0].result(timeout=70)
            start = time.perf_counter()
            cmd = api.step(jpeg, odom)
            check(cmd["action"] == "move_to" and 0 < math.hypot(cmd["dx"], cmd["dy"]) <= 2.501
                  and abs(cmd["dtheta"]) <= .75, f"{phase}: {cmd['reason']}")
            check(cmd["relocalized"] == (phase in ("bootstrap", "refresh")), phase+" fix mismatch")
            err = math.dist(Pose(**cmd["twin_pose"]).xyz, pose.xyz)
            events.append(dict(phase=phase, video_s=second, error_m=err, latency_s=time.perf_counter()-start,
                               action=cmd["action"], fixed=cmd["relocalized"], pose=cmd["twin_pose"]))
            if phase in ("bootstrap", "odom"):
                fraction = min(1., .8/cmd["step_m"])
                pose = advance(pose, {k: cmd[k]*fraction for k in ("dx", "dy", "dtheta")})
    return dict(events=events, passed=events[-1]["error_m"] < events[-2]["error_m"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("codex", "mock"), default="mock")
    parser.add_argument("--ablate", action="store_true")
    parser.add_argument("--live-loop", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)
    world = World()
    report = dict(mode=args.mode, cases=[], gt_source="manifest interpolation; outgoing travel bearing")
    print(args.mode, "(oracle smoke test)" if args.mode == "mock" else "GPT-6.3 Astra",
          "| GT uses interpolated positions and travel bearings")
    failed = False
    for atlas in ([False, True] if args.ablate else [True]):
        model = MockRelocalizer() if args.mode == "mock" else CodexAstraRelocalizer(use_atlas=atlas)
        print("Query + atlas" if atlas else "Query + text only")
        print("case             floor_ok hint_m  xy_m xyz_m yaw_deg  conf latency_s note")
        for case in CASES:
            row = evaluate(world, model, case, atlas)
            report["cases"].append(row)
            if "error" in row:
                failed = True
                print(row["case"], row["error"])
            else:
                print("{case:17}{floor_ok!s:8}{hint_err_m:6.2f}{pred_err_2d_m:6.2f}{pred_err_3d_m:6.2f}"
                      "{yaw_err_deg:8.2f}{confidence:6.2f}{latency_s:10.3f} {note}".format(**row), flush=True)
    if args.ablate:
        print("A/B   case              text XY m -> atlas XY m")
        rows = report["cases"]
        for a, b in zip(rows, rows[len(CASES):]):
            if "error" not in a and "error" not in b:
                print(f"      {a['case']:18} {a['pred_err_2d_m']:7.2f} -> {b['pred_err_2d_m']:7.2f}")
    if args.live_loop:
        try:
            loop = live_loop(model)
        except (RuntimeError, OSError) as exc:
            loop = dict(passed=False, error=str(exc))
        report["live_loop"] = loop
        failed |= not loop["passed"]
        print("HTTP loop", "PASS" if loop["passed"] else "FAIL", json.dumps(loop))
    if args.json_out:
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
