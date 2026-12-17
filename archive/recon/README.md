# Whitebox-first Real2Sim

Run from the repository root with Python 3.9+, NumPy, SciPy and Pillow 9.1+.
Rendering needs Blender (override with `--blender PATH`). Live iterations use an
authenticated Codex CLI with model access. Video input also needs ffmpeg and ffprobe.

## Try it

```sh
python3 -m recon.loop --demo --dry-run --out recon/out/demo
python3 -m recon.whitebox --demo --out recon/out/demo --run-blender
python3 -m recon.review --glb recon/out/demo/whitebox.glb \
  --spec recon/out/demo/whitebox_spec.json --scan recon/out/demo/demo.ply \
  --out recon/out/demo/review
python3 -m unittest discover -s recon -p "test_*.py" -v
```

Dry run writes the prior and `iter_01/prompt.txt` without starting Blender or
Codex. It reviews an existing `whitebox.glb` if present. Use a dedicated output
directory for each scan so an old mesh cannot be paired with a new survey.

## Reconstruct from a walkthrough

```sh
python3 -m recon.loop --scan /path/to/room.pcd --video /path/to/walkthrough.mp4 \
  --out recon/out/room --max-iters 4 --model gpt-6.3-astra
```

1. **Measure once.** Use a level, axis-aligned room scan in Z-up metres.
   Supported inputs are N×3 NPY, ASCII or little-endian PLY and ASCII or
   uncompressed binary PCD. The extractor fits a rectangular perimeter, splits
   gaps ≥0.75 m below lintels and groups interior returns into proxy boxes.
   Missing ceiling data defaults to 3 m above the floor. Occlusion can look
   like an opening. For known geometry, use `recon.whitebox --skeleton PATH`
   with `floor_z`, `ceiling_z`, `walls` and `openings`. Each segment uses XY
   `start` and `end` pairs. Opening `height` defaults to 2.1 m.
2. **Build and review in one loop.** Astra edits `scene_detail.py` against the
   video, eight extracted frames and the latest feedback. It imports
   `build_whitebox(include_proxies=False)` and replaces proxies while preserving
   the shell. Blender writes `scene.blend`, `scene.glb` and two views.
   The harness executes generated Python locally. Use trusted inputs.
3. **Inspect the evidence.** Each `iter_XX/` holds the prompt, review, maps,
   contact sheet and summary. LiDAR p90 uses nearest sampled surface points
   at nominal 5 cm spacing. The limit is 0.15 m indoors or 0.40 m with
   `"outdoor": true` in the review spec. Set `--p90-limit` to override.
   Go2 clearance uses the largest connected region after a 0.45 m clearance
   margin on a 10 cm grid. Each opening must reach that region.
   The loop exits 0 when geometry, navigation and the read-only visual critic
   pass, or 1 on exhaustion. `--no-visual-critic` keeps the sheet and skips
   visual scoring. Without video the critic can judge plausibility only.
