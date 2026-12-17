"""A single Builder-Critic loop over a fixed metric prior."""
import argparse
import json
from pathlib import Path
import shutil
import shlex
import subprocess

from .review import review
from .whitebox import BLENDER, prepare, run_blender

MODEL = 'gpt-6.3-astra'
CODEX = shutil.which('codex') or 'codex'


def build_master_prompt(work_dir, spec, video_path, review_report, critic_feedback, iteration,
                        blender=BLENDER):
    return f"""Goal:
100% faithful Real2Sim 3D reconstruction of the real scene in Blender (geometry, objects, materials, lighting, and traversable space).

Inputs (iteration {iteration}):
- LiDAR metric whitebox prior: whitebox_spec.json, whitebox_builder.py (Z-up metres, bounds_m={spec['bounds_m']})
- Real walkthrough video: {video_path or 'none'} (and ref_frames/ if present)
- Latest review report: {json.dumps(review_report, indent=2)}
- Latest critic feedback: {json.dumps(critic_feedback, indent=2)}

Outputs:
- Edit scene_detail.py so running it produces: scene.blend, uncompressed scene.glb, render_persp.png, render_topdown.png.

Environment:
- Working directory: {work_dir}
- Blender command (run automatically by the harness after your edit):
  {shlex.quote(str(blender))} --factory-startup -b --python-exit-code 1 --python scene_detail.py
"""


def run_visual_critic(review_sheet, lidar_map, review_report, model=MODEL, codex_bin=CODEX):
    sheet = Path(review_sheet).resolve()
    folder = sheet.parent
    schema, output = folder/'schema.json', folder/'visual_critic.json'
    fields = dict(passed={'type':'boolean'}, score_10={'type':'number'},
                  summary={'type':'string'}, concrete_fixes={'type':'array', 'items':{'type':'string'}})
    schema.write_text(json.dumps(dict(type='object', properties=fields, required=list(fields),
                                      additionalProperties=False)))
    cmd = [str(codex_bin), 'exec', '-m', model, '-c', 'model_reasoning_effort="low"',
           '--ephemeral', '--skip-git-repo-check', '-s', 'read-only', '-i', str(sheet)]
    if lidar_map and Path(lidar_map).is_file():
        cmd.extend(['-i', str(Path(lidar_map).resolve())])
    prompt = ('Goal: 100% faithful reconstruction of the real scene. '
              'Compare the simulation against reality (visuals and LiDAR review), '
              'point out all gaps between simulation and reality, and provide improvement suggestions. '
              'Set passed=true only when no meaningful gap remains. '
              'Review data: ' + json.dumps(review_report))
    subprocess.run(cmd+['--output-schema', str(schema), '-o', str(output), '-'],
                   cwd=folder, input=prompt, text=True, check=True)
    return json.loads(output.read_text())


def extract_frames(video, folder):
    folder.mkdir(exist_ok=True)
    seconds = float(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'default=nw=1:nk=1', str(video)], text=True))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
                    f'fps={8/seconds},scale=960:-2', '-frames:v', '8',
                    str(folder/'ref_%02d.jpg')], check=True)
    if not list(folder.glob('ref_*.jpg')):
        raise ValueError('No walkthrough frames decoded')


def run_builder(prompt, out, model, codex_bin):
    subprocess.run([str(codex_bin), 'exec', '-m', model, '--sandbox', 'workspace-write',
                    '--skip-git-repo-check', '--ephemeral', '-'],
                   cwd=out, input=prompt, text=True, check=True)


def run_loop(out, scan=None, demo=False, video=None, max_iters=4, model=MODEL,
             no_visual_critic=False, dry_run=False, blender=BLENDER, codex_bin=CODEX):
    if max_iters < 1:
        raise ValueError('max_iters must be positive')
    out = Path(out).resolve()
    video = Path(video).resolve() if video else None
    spec, scan = prepare(out, scan, demo, blender=blender, render=not dry_run)
    refs = out/'ref_frames' if video else None
    if video and not dry_run:
        extract_frames(video, refs)
    report = feedback = None
    whitebox = out/'whitebox.glb'
    if whitebox.exists():
        report = review(whitebox, spec, out/'prior_review', scan,
                        refs if refs and refs.exists() else None, blender=blender)
    for i in range(1, max_iters+1):
        folder = out/f'iter_{i:02}'
        folder.mkdir(exist_ok=True)
        prompt = build_master_prompt(out, spec, video, report, feedback, i, blender)
        (folder/'prompt.txt').write_text(prompt)
        if dry_run:
            print(f"Dry run: {folder/'prompt.txt'}; whitebox review: "
                  f"{report['passed'] if report else 'no GLB available'}")
            return 0
        summary = dict(iteration=i, passed=False)
        try:
            run_builder(prompt, out, model, codex_bin)
            outputs = [out/name for name in ('scene.glb', 'scene.blend',
                                              'render_persp.png', 'render_topdown.png')]
            before = {p:p.stat().st_mtime_ns for p in outputs if p.exists()}
            run_blender(blender, out/'scene_detail.py')
            for path in outputs:
                if not path.is_file() or path.stat().st_mtime_ns == before.get(path):
                    raise ValueError(f'Missing or stale output: {path.name}')
            report = review(outputs[0], spec, folder, scan, refs, blender=blender)
            feedback = None if no_visual_critic else run_visual_critic(
                report['visual_sheet'], folder/'lidar_residual_map.png', report, model, codex_bin)
            passed = ((report['lidar'] is None or report['lidar']['passed'])
                      and report['nav']['passed'] and (no_visual_critic or feedback['passed']))
            summary.update(passed=passed, review=report, visual_critic=feedback)
        except (subprocess.CalledProcessError, ValueError, OSError) as exc:
            feedback = {'execution_error': str(exc)}
            summary.update(feedback)
        (folder/'summary.json').write_text(json.dumps(summary, indent=2))
        print(f"Iteration {i}: {summary.get('execution_error', summary['passed'])}")
        if summary['passed']:
            return 0
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--scan', type=Path)
    source.add_argument('--demo', action='store_true')
    parser.add_argument('--video', type=Path)
    parser.add_argument('--max-iters', type=int, default=4)
    parser.add_argument('--model', default=MODEL)
    parser.add_argument('--no-visual-critic', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--blender', default=BLENDER)
    parser.add_argument('--codex-bin', default=CODEX)
    return run_loop(**vars(parser.parse_args()))


if __name__ == '__main__':
    raise SystemExit(main())
