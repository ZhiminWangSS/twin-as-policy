# Round 3 · Daylight and surface review

深圳清华信息港 · 科研楼与主题园区

The reference is the supplied 7 min 39 s walkthrough. The [calibration sheet](calibration_comparison.png) pairs the north-up view with Amap and the two principal exterior views with frames 52 and 23. The [surface sheet](review_surfaces.png) uses extra close-up views of the same scene to compare materials. Those three views illustrate finishes and do not claim to reproduce the phone poses. They leave the seven saved cameras untouched.

## Independent reviewer’s findings

After the first Blender 5.3.1 render pass, the dedicated reviewer compared all seven 65% previews and three detail views against the previous renders, the z18 comparison and frames 11, 23, 30, 34, 40, 43, 52 and 53. The reviewer found better directional shadows, cooler shade, more readable Go2 foot contacts, clearer canopy reflections and more convincing road aggregate and stone variation. The table records the remaining issues and the changes made after review.

| View and reference | Reviewer’s finding | Refinement |
| --- | --- | --- |
| [Garden threshold](render_go2_pov.png) · 23 | Two grout lines ended abruptly where the walk crosses the plaza. The drain was uniformly matte. | Masked the overlapping inlays and used curb distance for edge staining so occlusion from the hidden bars cannot imprint a second grid. Softened the fine joints, preserved the graphite bands and varied the drain’s wet sheen. |
| North drive · 30 | The asphalt read well but the striped curbs had perfect paint. | Used separate curb materials with granular chips exposing concrete. Kept the arrow and road lines crisp. Paired wear tracks vary reflectance on the north approach and rotary. |
| Garden paths · 40, 43 | Brown running bond missed the mixed herringbone. Grass looked like carpet. Overlapping stones left a black triangle at the bend. | Changed to interlocking pairs with grey, dusty red and ochre variation, recessed mortar and fine grain. Added straw tones, directional blades and a softer turf edge shadow. Varied stone tint and darkened near grade. Filtered submillimetre self-intersections on the stepping stones and excluded their coincident surfaces from the dirt calculation. The repeated close-up cleared the black patch. |
| [Entrance](render_research_bldg.png) and [oval hall](render_hall.png) · 52, 53 | Bright strips behind the entrance logo and pale reflections behind the hall letters competed with the signs. The risers looked new. | Reduced entrance glare, darkened the reflective glass, varied pane tint and small normal deviations by glazing bay, and shaded the lower edge of each riser. |
| [Gate](render_gate.png), [aerial](render_aerial.png) and [map](render_ortho_amap.png) · 34 and z18 | Some treetops looked like lace. Distant rows blended into grass. The sky was pale and the roof and grass mottling looked too similar. | Increased foliage opacity toward crown centres while keeping irregular silhouettes, varied leaf warmth and strengthened blue above the horizon. Changed roof and lawn texture frequencies and reduced their broad contrast. |
| [Atrium](render_atrium.png) · 11 | Green glass, an overly distinct exterior and a hot counter highlight distracted from the stair and kiosk. | Neutralised the glazing, increased transmission roughness slightly, softened the counter finish and moved warm illumination closer to the kiosk. |

## Lighting and material choices

The new sky uses Blender 5.3.1’s multiple-scattering model. Its solar disc is disabled so one finite sun supplies the directional shadows. I chose a western sun 41° above the horizon, 0.85° across, with blue sky fill and warm interior area lights. The light direction and exposure are visual estimates. The source contains no measured sky radiance or surveyed sun position.

Cycles uses AgX Medium High Contrast at −0.65 EV, up to ten bounces with four diffuse, four glossy and eight transmission bounces, adaptive sampling at 0.032 and Open Image Denoise with albedo and normal passes. Sample ceilings are 16 for the map, 24 for the aerial, 40 for the exterior perspectives and 56 for the atrium. Surface height variation uses bump normals. Transparent shadow rays through glazing approximate light transmission without requiring refractive caustics.

The Blender file stores the procedural shaders. The GLB includes five pairs of embedded colour and normal textures for the ground finishes. These use repeating UVs and approximate the Blender materials. View-dependent dirt, custom shadow filtering, foliage cutouts, scene lighting, AgX and denoising remain specific to Blender. The fixed tree envelopes, distant building masses, and the cyan navigation overlay in the Go2 view remain visibly modeled.

## Geometry and navigation checks

- The reviewer independently compared all 25 source batches, including 352,739 vertices, 412,612 faces, bevel settings and 14 sign definitions. The pre-validation scene record matched the baseline.
- The final saved Blender scene yielded the same geometry fingerprints on all 39 mesh objects. The comparison included local vertex coordinates, ordered polygon loops and world transforms. The exported GLB retained identical per-node triangle coordinates, winding and transforms across 40 mesh nodes and 671,390 triangles, after sorting out changes in material grouping.
- The original and regenerated `campus_manifest.json` have identical bytes, with SHA-256 `5138075bf4d15b60fe7a19e6518c2d537d2ddde13952e3174771cab2810a49e3`. This preserves the GCJ-02 anchor at 113.9471° E, 22.553° N, building footprints, all seven camera definitions, 124 waypoints, 130 directed edges and the 18-edge, 117.258 m illustrated route.
- The north-up 1280 × 1280 map retains the 352.96 m span and z18 source crop from (360, 125) to (1000, 765). The supplied z19 tiles still have no imagery.
- Blender’s geometry test returned **5,558 positions checked and zero flags**. The 56 separate stair-centre rays had a maximum vertical discrepancy of 4.01 mm or less. The ordinary checks sample static support and two body heights. They exclude stair and lift motion, signage, overlays and moving objects. Survey accuracy and real-world traversability remain unverified.

## Final inspection

All seven PNGs decoded at the calibrated sizes and differed from their previous versions. The Blender 5.3.1 verification run reopened 39 scene meshes and reimported 40 GLB meshes, including the baked route, with the ground maps present. The final Go2 view has a single visible joint grid. The original robot pose leaves a nominal 7.6 mm between the lowest foot vertices and the walking slab, so a small separation can be visible in the shadow. The straight raised lawn boundary and some angular crown outlines also remain because the mesh was held fixed.

## Reproduction

Run these commands in the project directory. The first rebuilds the scene, exports the GLB and manifest, renders all seven views and runs the calibration helper. The second reopens the exports for verification. The third creates the optional material comparison using the saved scene in memory. Keep the two shader and export modules beside the main script. Both comparison sheets use host Python with Pillow and macOS fonts.

```sh
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python reconstruct_tsinghua_harbor.py
HARBOR_VERIFY_ONLY=1 /opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python reconstruct_tsinghua_harbor.py
/opt/homebrew/bin/blender --factory-startup -b tsinghua_info_harbor.blend --python-exit-code 1 --python review_surfaces.py
```
