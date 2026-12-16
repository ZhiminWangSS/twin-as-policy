# 深圳清华信息港 · Round 3 lighting and surface review

[Walkthrough comparison](calibration_comparison.png) · [Surface study](review_surfaces.png) · [West entrance](render_entrance.png) · [Atrium](render_gallery.png) · [Aerial](render_aerial.png) · [North-up projection](render_ortho_amap.png)

**The geometry freeze holds in both files.** Every mesh has the same transform, position data, ordered triangle indices and triangle positions as in the pinned Round 2 exports. All 263 navigation edges pass in the generated scene, reopened BLEND and reimported GLB.

## What informed the lighting

The source is the 3840 × 1920 equirectangular recording `VID_20261216_120043_00_001.mp4`. FFmpeg decoded 16 walkthrough views and eight downward studies from the original file. The [camera list](scene_views.py) preserves the original 16 estimated poses. [Surface views](surface_views.py) use a 78° horizontal field and −42° pitch. For the garden axis, the downward study uses a 1.6 m eye height, while the navigation render retains the 0.46 m robot camera. The north-up camera still spans the 705.92 m z18 footprint. The z19 imagery showed placeholder tiles.

The recording shows a pale, hazy sky with low chromatic contrast in shadow. The scene uses a multiple-scattering sky, neutral diffuse fill and a separate 1.3° sun from the southwest at 47° elevation. The sky disk is disabled to avoid counting the sun twice. This is a visual fit. The recording provides no measured light levels or surveyed sun angle. Some shadows are more directional than in the footage. The sky fill, glass transmission and warm interior fixtures were adjusted together. The opal roof has a cool emission term to approximate diffuse daylight in the enclosed light well.

Blender 5.3.1 ran Cycles on CPU with OpenImageDenoise and AgX Medium High Contrast. Exposure varies by viewpoint to approximate the recording's auto-exposure. There is no grading on the comparison sheets. They use the original rectilinear images on the left and the Cycles files on the right. Camera poses and heights are approximate, so use the pairs for visual comparison only.

## Independent review and revisions

An independent reviewer checked the [initial renders](work/r3/preview/) against [decoded frames](work/r3/video/), inspected the material assignments and compared the actual geometry streams against Round 2. A [second preview](work/r3/test2/) checked the changes before the full Blender run.

| Reference | Reviewer finding | Revision and visible result |
| --- | --- | --- |
| 02:57, 03:18 · Plaza and garden axis | The shaded walkway was dark blue. Sand and mineral grain were too strong. | Added neutral sky fill, retuned the sun and raised the garden-axis exposure. Reduced isolated bright grains. The darker pavement bands and smaller recessed joints remain distinct. |
| 03:03, 06:29 · West glass | Saturated ribbon windows, excessive glare over exhibition lettering, bright amber interior. | Neutralized the upper glazing and adjusted the west coating and transmission. The [portal](render_eco.png) shows the reflected skyline behind the title. Warm fill near the entrance is localized. |
| 03:48, 05:19 · Rotary and brick path | R&D shrubs had an untreated material. Strips on the brick path produced heavy gray lines. | Applied leaf maps to the shrubs and the same crosswise running bond to the existing raised strips and paving below. Kept separate worn black and yellow paint finishes. Reduced asphalt sparkle. |
| 05:45 · Garden | Lawn color variation was too strong and crowns read as solid facets. | Reduced the green and yellow contrast. Clustered leaf masks let light through the crowns. Interpolated shading normals soften the existing faces. The [garden](render_garden.png) shows broken shadows on the grass. |
| 01:36, 02:34 · Gallery and stair | At grazing angles the roof and rail glass turned black. | Removed spurious internal reflection on the exit side of straight-through rays. Added diffuse skylight radiance. The [stair](render_stair.png) and trusses are lit through the roof. |
| 01:06, 06:58, 07:10 · Indoor finishes | The corridor had broad rectangular highlights, the lobby was too bright and the lift metal looked matte orange. | Removed glossy visibility from fill lights and raised the small downlight radiance. Reduced polished stone roughness, adjusted bronze and separated warm and cool lighting. Individual reflections are visible on the [corridor floor](render_corridor.png). |

The reviewer rechecked 11 revised views and six surface studies, verified the saved file hashes and reproduced the shade comparison below. The review confirmed that the roof and rails transmit light, the portal lettering reads over the reflections, and the curb, brick and garden materials remain distinct.

As a color check, the center half of the garden-axis frame between 74% and 94% of image height averaged RGB (53, 78, 104) in the first preview, (113, 117, 123) in the final robot view and (129, 128, 130) in the video. This checks the shade cast only. The two cameras have different heights.

## Portable surfaces

[scene_gltf_maps.py](scene_gltf_maps.py) creates 18 seeded, repeating sRGB color and tangent-space normal pairs. Metric UVs follow the architectural axes. Height gradients are periodic and only affect shading. Tile batches, mineral grains, joint darkening, aggregate, paint loss, grass, leaf masks and carpet weave are baked into the maps. Normal maps use linear data. Roughness varies procedurally in Cycles. The GLB uses per-material roughness. No texture, shader or light displaces geometry.

The build exports the portable Principled materials first and then adds Cycles-specific glass, leaf normals and roughness in [scene_shading.py](scene_shading.py). Both files embed their textures. Three.js r170 loaded the GLB in Node with Pillow decoding the PNGs. The [loader check](work/r3/three.json) found 36 unique images, 31 mapped materials and 156 textured primitives with matching UV counts, finite coordinates, mipmapped repeat sampling and correct color spaces. Headless Chrome closed during startup, so the check covers decoding and loading only. The viewer supplies environmental lighting and reflections. Cycles lighting is not baked into the diffuse maps.

## Frozen geometry and navigation

The manifest SHA-256 remains `28e817590f15f7419a1d48ab1a0be4dfb26ed8b7889a1af51abfe301cf288dbb`. The builder also compares the reconstructed spatial fields with the frozen manifest before saving. The graph has 253 connected nodes, 263 edges and 216 timed events.

| Probe target | Poses | Support locations | Flags |
| --- | ---: | ---: | ---: |
| [Generated scene](work/r3/final.log) | 69,837 | 209,511 | 0 |
| [Reopened BLEND](verification.json) | 69,837 | 209,511 | 0 |
| [Imported GLB](verification.json) | 69,837 | 209,511 | 0 |

The [independent comparison](work/r3/audit_geometry.json) pins the original file hashes and checks all 194 meshes and 540,625 triangles in each format. BLEND verification includes edge connectivity, polygon loops and winding. GLB verification reads the raw binary accessors per primitive. Both changed-mesh lists are empty. The maximum observed step is 0.15 m. The additional full-width check found zero intrusions for 139 trunk and palm bases against 61 road and path axes. These checks apply to the modeled route with the same static obstacles, door states and lift motion as in Round 2.

## Remaining limits

Tree silhouettes, trimmed hedges, plant stems, vehicles and distant context retain their original simplified shapes. The brick walk crosses modeled asphalt where the video shows a narrower planted verge. The unoccupied facade bays use reflective opaque backing. Glazing behind the helical stair remains darker than the courtyard in the footage. The lab wall, lift reflections and fine lettering remain approximate. Low-sample denoising softens small details. The walkthrough contains people and traffic that are absent from the frozen scene. The 64.6 MiB GLB retains the original uncompressed geometry and all texture pairs.

Blender reported a denied external thumbnail-cache write during save. Both files reopened successfully. The exporter also logged a shared-sampler warning for the crown color and alpha channels. The loader verified the repeat and filtering settings and the leaf alpha cutoff.

## Reproduction

Run in the scene directory with FFmpeg, Pillow, Blender and Node 24 available. The [baseline directory](work/r3/baseline/) contains the original Round 2 exports required for exact comparisons. Keep those files unchanged.

```sh
python3 surface_views.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python reconstruct_scene.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_frozen.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_scene.py
node verify_web.mjs
python3 compare_shading.py
shasum -a 256 campus_manifest.json
```
