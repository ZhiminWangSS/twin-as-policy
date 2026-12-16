# 深圳清华信息港 · Round 1 spatial review

The exported model passes the **modeled clearance and file integrity checks**. The horizontal datum is tied to the supplied tiles. Absolute building corners, floor heights and video poses have no independent survey control. Treat this as a navigation blockout with inferred dimensions. It does not establish centimetre accuracy or authorize autonomous operation on site.

[Orthographic render](render_ortho_amap.png) · [Aerial](render_aerial.png) · [Route and reference comparison](route_audit.svg) · [Reimport checks](verification.json)

## Reference geometry

The [vector map](amap_ref/amap_vector_z18.png) and [labeled satellite](amap_ref/amap_satellite_labeled_z18.png) cover the same 25 tiles. Both z19 images show placeholders. I used vector outlines for ground registration, the unobstructed satellite for roof breaks and courts, and the 360° video for the entrance and changes of level. The aerial looks southeast from the northwest to expose the west entrance and plaza. Only the orthographic image is north-up.

The supplied longitude and latitude are the requested point within the tile mosaic. Web Mercator tile coordinates put it at **(702.991929, 541.768525)** from the top left. Using pixel (640,640) as that origin would shift the scene by 64.36 m. The camera looks vertically down at ENU (−34.74005, −54.17466) with zero rotation and 705.92 m image width. The crop is 1280 × 1280. Measurements use the supplied 0.5515 m per pixel, with one metre per Blender unit. The affine matrices use homogeneous column vectors. ENU height is relative to the plaza. Standard glTF Y-up conversion is reversed on Blender import.

| Check | z18 location in pixels | Observation |
| --- | --- | --- |
| Traffic circle | center (630,457), radius about 34 | Projected center (630.008,456.998), radius 34.02. East arm meets the pedestrian axis. |
| Gate 北2门 | (637,333) | The POI marks the control island. Walkable bypass at (639.63,333.05). |
| 科研楼 | north edge near (775,389) to (820,390) | Taper runs to (884,485). The court between the tower and south wing is open at (880,506). |
| 研发楼 | B begins near (486,532), A ends near (750,587) | Two distinct blocks, connecting lower span, north-facing canopy and south loop road. |
| 西北楼 | (479,329)–(573,446) | L-shaped north wing and separate lower south mass. |
| Outer roads | 科苑北路 west, 北环大道 south, 高新北六道 northeast | Same order, bend direction and crossings in the plan. Outside the campus the road widths, elevations, green belts and neighborhood masses are contextual approximations. |

These are consistency checks on the source used to draw the model. They are not independent ground-truth error measurements. The [manifest](campus_manifest.json) contains the campus polygons, street centerlines, camera settings and named indoor zones. The reference mosaic is not used as a rendered floor.

## Walkthrough evidence

I checked the supplied rectilinear views and decoded the original 3840 × 1920 panorama directly with FFmpeg, including two-second samples and intermediate views. The path contains 216 timed observations and interpolated control points over 529.35 s. The planned path removes consecutive holds and keeps revisits. Its modeled length is 505.43 m including the lift. Coordinates denote floor contacts, not camera height. Travel direction and camera yaw can differ.

| Time | Correspondence |
| --- | --- |
| 00:00–00:45 | Inner lab, shared desks, window side, glazed side rooms, Velabot.AI vestibule. |
| 00:46–01:27 | Turn toward the end window, reverse at about 00:55, pass the same lab again at 01:06, continue past the cabinet and 302A to the third-floor landing. |
| 01:27–02:20 | South along the atrium gallery, across the bridge, clockwise descent with repeated views of the west glazing and reception. |
| 02:20–02:52 | Pass the kiosk and desk, turn near the branching runner, cross the west door around 02:40 at pixel (771.03,473.23), descend three exterior risers. |
| 02:52–04:45 | Cross the plaza between the paired garden stairs. Pass the planters. Follow the rotary clockwise from east through the south R&D entrance and west junction to the north arm. |
| 04:45–06:11 | Approach 北2门, turn before the gate at the motto stones, pass the parking corner and follow stepping stones to a gap between plaza planters. |
| 06:11–07:10 | Return south past the oval exhibit, ascend to the terrace and re-enter the west door around 06:50. Follow the other lobby branch to the lifts. |
| 07:10–08:24 | Wait, board around 07:51, stop with doors open at floor 2 around 08:10, reach floor 3 around 08:22 and exit. |
| 08:24–08:49.35 | Third-floor marker, atrium on the left, 302A, corridor, return through the lab entrance. The clip ends inside the suite. |

The source has no georeferenced pose stream. Times between observed landmarks, the precise line across open paving, the suite partitions, the 4.5 m floor interval, 30 risers per turn, terrace rise, grade, vegetation and unvisited areas are estimates. No interior access is implied for unrelated buildings. The lift uses one movable mesh named `LiftCar`. It rests at L1. Place the platform at the current stop before boarding or alighting and translate it with the robot on lift edges. A static GLB viewer leaves it at L1.

## Independent critique and implemented fixes

A separate reviewer inspected both Amap layers and the actual orthographic PNG, audited the graph, checked road centerlines against footprints, and reopened the first color BLEND. The reviewer independently increased sampling density to 2 cm and found zero clearance flags in 36,736 poses on the initial 230-edge graph. That check did not cover every mapped approach.

| Finding | Change and regression check |
| --- | --- |
| The first Cycles pass was nearly white. Overlapping green belts produced dark seams. | Explicit material base colors, distinct belt elevations and a uniform unshadowed color pass for the map. The reviewer rechecked the color render against both maps. |
| The diagonal road crossed the podium and research footprint from about (773,368) to (876,484). 东北门 was inside the mass. | Cut a continuous 4.4 m high passage at grade under the traced envelope, align gate posts across the lane and test the full link through both east gates. This vertical arrangement is a hypothesis. Amap provides a line and no reliable section. The filmed path never uses this passage. |
| The outer guard separated the second-floor landing from the spiral. | Opened the guard at the landing, extended the slab to meet the stair and added a tested connection from tread 30 through the L2 hall to the lift. |
| Gate coordinates pointed to booths. The initial stair approach had a small conservative sphere bound. | Separate gate POIs and access node IDs, add all six approaches and move both plaza step approach points away from the riser. |
| First internal probe found 93 failed poses on seven edges. | Closed the lift sill gap, opened the curb at the brick path, adjusted the planter approach and bollard spacing, moved a trunk off a footpath, and refined overlapping sphere tests at the stair foot without shrinking the torso. The enlarged graph exposed 30 additional failed poses at the parking curb. The final model opens that crossing too. |

## Final verification

The graph has one connected component with **253 nodes and 263 undirected edges**. This includes 192 walk links, 69 stair links and two vertical lift links. Every consecutive pair in the planned route is an edge. All times increase, including holds, and cover the full recording.

Each probe uses world-space Blender mesh triangles. At most 2 cm separates adjacent samples. Downward support rays run at the center and 15.5 cm to either side. The torso envelope is 0.78 × 0.46 × 0.40 m with its base 0.24 m above the path. Twelve covering spheres follow the edge direction and stair grade. Near contacts are retested with eight smaller covering spheres per intersecting cell. The maximum observed support step is 0.15 m against a 0.16 m limit. The cabin BVH is translated through both vertical edges while fixed geometry stays in place. Missing support or body contact aborts the build before saving.

| Geometry tested | Edges | Poses | Support locations | Failures |
| --- | ---: | ---: | ---: | ---: |
| Generated mesh | 263 | 69,837 | 209,511 | 0 |
| Reopened BLEND | 263 | 69,837 | 209,511 | 0 |
| Imported GLB | 263 | 69,837 | 209,511 | 0 |

The independent reviewer checked the final file hashes, confirmed the new L2 connection and verified all four eastern passage links. They reported no remaining blocker in the reviewed geometry.

Both imports contain 151 meshes and 26,320 triangles with matching world bounds and finite coordinates. Both PNGs decode. Checks are discrete and assume open doors. They do not test gait, dynamic obstacles, access permission, or all possible in-place rotations. Terrain and surface heights outside the graph have no traversability guarantee.

## Reproduce

Run from this directory before the harness freezes the manifest. After freezing, run the verification script alone to audit existing exports. Hashes are in [verification.json](verification.json).

```sh
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python reconstruct_scene.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_scene.py
python3 route_audit.py
```
