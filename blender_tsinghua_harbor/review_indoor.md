# Indoor walkthrough review · 深圳清华信息港

I compared the first [Cycles comparison sheet](indoor_comparison.png) with the extracted frames at 07:36, 00:54, 01:42 and 06:30 and checked the surrounding sequence in all seven contact sheets. The observations below refer to the first previews recorded in `work/preview2.log`. The comparison sheet may show a later revision. I inspected the geometry and validation code and existing probe records without running another Blender build.

## Visual findings

| View | Evidence from the walkthrough | Finding and recommended adjustment |
| --- | --- | --- |
| Robotics suite · 07:36 | A robot arm enters at the left edge. A light stand and white divider sit in front of a dense bank of desks. The floor takes up about half the view. The opening pass at 00:00–00:22 also shows the pantry, tripods and white swivel chairs. | The divider, chairs and black ceiling slats are recognizable. The first preview looks squarely down a symmetric aisle, misses the arm and gives the ceiling too much space. Move toward the robot, pitch down and vary the lit screens. Keep the central walking line open. |
| Office corridor · 00:54 | The red cabinet and floor box are on the right when leaving the suite and on the left on the return at 07:26. Two rows of bright reflections run along the pale tiles between dark borders. A stone portal frames the brighter passage beyond. | The floor bands and portal read well. The first preview put the near cabinet on the wrong side and ended at a blank wall. Check the outgoing and reverse views together after moving the cabinet and adding light at the far end. Preserve distinct highlights on the tiles. |
| Spiral stair · 01:42 | Dark edging follows both sides of the pale fan-shaped treads. Through the curved glass, the entrance is visible below left and a green roof above right. At 01:14 the roof is visible from the gallery. | The tread pattern, glass and handrail communicate the turn. The initial view shows mostly curtain wall beyond the rail. Aim slightly outward to bring the entrance and green roof into the same frame. |
| Reception · 06:30 | Dark runners branch toward opposite sides of a pale feature wall. The curved white desk sits at the right under the stair. The white enclosure on the left is clearer at 06:32–06:34. | The desk occupies roughly 38% of the preview width versus 26% in the phone frame. A planter obscures the right branch. Back the camera toward the entrance and frame both routes before changing the layout. These percentages describe the images only. |

The return sequence shows the lift lobby at 06:38, the metal car interior at 06:54–07:08 and a visible floor 3 marker at 07:10. This supports the suite’s floor assignment. The paired static lift openings, room numbers, exact wall positions, camera poses, 4.2 m storey spacing and 28 steps per turn are modeling choices. The footage provides no independent metric calibration for them.

## Geometry and clearance

- **Baseline preservation.** Comparing `work/before_indoor.json` with the reviewed `work/probe.json` showed identical frame, building records and navigation data apart from validation. This includes all 124 waypoints, 130 edges, timings, planned path and length. The exterior map scale anchors the building. It does not establish the accuracy of individual rooms.
- **Doorways.** In `harbor_lab.py` the aisle runs from local x = 84 to 89 m at y = 21.7 m before turning toward the vestibule. In `harbor_corridor.py` the open leaves and handles at y = 20 m leave about 1.70 m between the innermost handle faces. The stone portal at y = 7.6 m has a nominal opening of 2.04 m. These dimensions come from the modeled parts at those sections.
- **Low body clearance.** The preview log reports 5,558 samples with zero flags across the whole route graph. In `reconstruct_tsinghua_harbor.py`, 70 ordinary edges receive downward support rays and 0.234 m radius proximity checks at 0.265 and 0.455 m above the hit. Sampling is approximately every 8.5 cm or closer, including repeated endpoints. This test skips stair and lift transitions.
- **Stair support.** The 56 descending waypoint rays hit within the 1 cm tolerance. The maximum recorded difference was below 0.001 mm. This measures agreement between two generated representations of the same stair. The test samples one point per tread and leaves lateral foot placement, the landing edges and gait unverified.
- **Initial overhead finding.** The separate 2,841-position check in `work/envelope.log` flagged three adjacent samples halfway from `kiosk` to `runner` at fractions 0.500, 0.517 and 0.534. A 0.22 m radius sphere centered 1.61 m above the route approached the stair underside. The first pass therefore left a clearance issue despite passing the low body test. The subsequent change in `harbor_interior.py` raises the underside by 0.155 m while retaining the top surface. The revised second-floor landing also narrows to a wedge alongside the ascending step, avoiding a full rectangular slab beneath it. The new assertion rejects any overhead flag. The follow-up run in `work/build_indoor.log` reports zero flags for both the 2,841 overhead positions and the 5,558 low body samples.

The overhead test samples four heights on edges at or above lobby level, including the spiral and excluding vertical lift travel. Neither test checks a continuous swept volume, moving doors, temporary barriers or occupants. The red-and-white tape visible around 01:34–01:36 is a reason to distinguish modeled connectivity from access at the time of filming.

## Final rebuild and verification

The four reference images in the [comparison](indoor_comparison.png) come from the 960 × 544 original. The two extracted intervals contain 71 and 40 frames respectively. All 111 JPEGs decoded at native resolution. The sheet uses the same four timestamps at left and the revised 1280 × 720 Cycles views at right. Each image retains its aspect ratio. No camera pose was solved from survey control.

The revised suite view brings the mobile robot, softbox and workstation equipment into the same sightline. The floor standing fire box and wall cabinet are on the right when heading out. The stair view includes the green roof beyond the handrail. The entrance below is partly hidden by the guard and slab. Temporary staff, loose clutter and barrier tape were omitted. The paired lift cars represent separate open-door states at levels 1 and 3, with vertical travel handled by the graph. The kiosk, reception lettering, plaques and desk positions are approximations. The video does not establish a permanent bank of turnstiles, so the entry has access equipment and queue posts beside the path.

| Output | Bytes | Check |
| --- | ---: | --- |
| [Blender scene](tsinghua_info_harbor.blend) | 14,274,423 | Reopened in Blender, 80 meshes |
| [Full GLB](tsinghua_info_harbor.glb) | 43,834,404 | Reimported, 81 meshes with the static route and robot |
| [Web GLB](tsinghua_info_harbor_web.glb) | 6,569,744 | 38 original web node names, Draco primitives, 26 embedded WebP images |

The four geometry batches contain 174,236 triangles before merging the new lettering into the web batches. They previously contained 35,920. The web export retains the section and picking material names used by the viewer. Distinct PBR finishes that share a class retain their individual maps, with the source finish stored in the material extras. The node and material checks cover the asset contract. Browser interaction and frame rate were not tested.

| Geometry test | Source batches | Decoded web triangles |
| --- | ---: | ---: |
| Support and body samples | 5,558 clear | 5,558 clear |
| Tread center rays | 56 passed | 56 passed |
| Maximum absolute vertical discrepancy at tread centers | 0.00046 mm | 0.0684 mm |
| Four-height envelope samples | 2,841 clear | 2,841 clear |

The model and decoded export use the same 124 waypoints and 130 edges. The frame, building footprints and all navigation fields except validation compare equal to the baseline. The [grid](traversability_grid.json) and [overlay](traversability_overlay.png) were regenerated with the original ground-level classification and route reinforcement. Both are byte-identical to the prior versions. The grid cannot represent stacked floors. The upper-floor checks above use the 3D meshes.

### Reproduce the indoor outputs

Run in the project directory with Blender 5.3.1, FFmpeg and Pillow. The source path is set in indoor_reference.py. The optional before_indoor files under work preserve this session's baseline for comparisons.

```sh
python3 indoor_reference.py
HARBOR_VIEWS=indoor_lab,indoor_corridor,atrium,indoor_lobby HARBOR_SAMPLES=14 /opt/homebrew/bin/blender --factory-startup -b --python reconstruct_tsinghua_harbor.py
/opt/homebrew/bin/blender --factory-startup -b --python export_web_twin_and_traversability.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_indoor.py
python3 indoor_sheet.py
```

## Final visual review

The final [side-by-side views](indoor_comparison.png) make all four locations recognizable. At 07:36 the arm now frames the left edge and lit monitors sit beyond the divider. The desks still look sparser and more orderly than in the footage. At 00:54 the cabinet is on the correct side and the far opening is bright, though the passage looks shorter and the floor reflections broader. At 01:42 the glass rails and dark tread borders convey the turn, but the lower entrance remains hard to identify and only a sliver of the green roof is visible. At 06:30 both runner branches are visible and the desk scale is closer. The left enclosure and stair underside still occupy more of the frame than in the video. These views support landmark recognition and route interpretation. Precise camera alignment and indoor dimensions remain estimates.
