# 深圳清华信息港 · Round 2 geometry review

[16 video and render pairs](geometry_comparison.png) · [Aerial](render_aerial.png) · [West entrance](render_entrance.png) · [Go2 view](render_go2_pov.png) · [Stair and reception](render_stair.png) · [Reimport checks](verification.json)

**The modeled route passes all 263 edges in both exports.** The [Round 1 manifest](campus_manifest.json) is unchanged. Its SHA-256 is `28e817590f15f7419a1d48ab1a0be4dfb26ed8b7889a1af51abfe301cf288dbb`. The build checks the digest before construction, compares regenerated spatial fields to the frozen data and leaves the file untouched. The original z18 GCJ-02 calibration, footprints, 253 nodes, 216 timed events and 505.43 m trajectory are retained. The validation field in the frozen file describes Round 1. The separate verification JSON records this revision.

## References and interpretation

FFmpeg decoded the original 3840 × 1920 panorama from the Desktop. [Indoor samples](work/indoor_frames/) cover seconds 0–162 and 408–528 at two-second intervals, plus 529 s, for 144 full-resolution JPEGs. [Perspective frames](work/rect/) use the yaw, pitch and horizontal field in [scene_views.py](scene_views.py). The views share an 8:5 aspect ratio. The left column shows the original recording and the right shows Cycles CPU renders with OpenImageDenoise. Camera positions and headings are visual estimates in the frozen architectural frame. The Go2 camera is 0.46 m above the local datum, so the video has a higher viewpoint. The aerial uses the Round 1 oblique camera. The source has no matching airborne footage.

The model resolves the filmed research building route, public garden, rotary, north parking area and R&D frontage. Amap z18 informs the roof outlines and placement of rooftop equipment banks. Separate L01, L02, L03 and Atrium objects support cutaways. LiftCar includes the platform, shell and fittings and rests at L01. Translate that single object to the selected stop for lift traversal. The recorded indoor descent is a two-turn helix with a bridge and landing. The straight exterior flights are at the terrace and garden. No additional indoor stair was inferred in unfilmed rooms.

## Independent review and corrections

An independent reviewer inspected the initial [12-pair sheet](work/test/before.png), decoded original frames at 154, 183, 198, 228, 389 and 418 seconds, and checked the geometry and reimport results. The reviewer also built a separate full-width road test for trees. The final sheet includes four additional views covering the plaza stairs, car park, motto stone and inner lab.

| Evidence | Finding and correction |
| --- | --- |
| 00:00–00:45 | The first office pass lacked a dark window-side shelf and detail on the fan. Added shelving, a hub and radial grille, equipment and storage in the inner lab. Moved a tripod clear of the chair and shifted the shelf away from the window-side walking line. Reframed the blue logo and 远行光年科技（深圳）有限公司 lettering and moved the display stand off that sightline. |
| 01:06–01:22 | Added the missing blue suite plaque over the access reader. Retained the 302A marker, glass doors, fire cabinets and change to stone finishes. |
| 01:36–02:34 | Added roof trusses, attachment points, glass rail uprights and continuous sloped stair soffits. The kiosk lacked a front counter and awning. Added a pitched yellow valance, glazed service window and adjacent dark screen. The helix has 60 individually modeled treads with nosings and the L02 exit remains open. |
| 02:57–03:03 | The first west view cropped 科研楼 and the canopy lacked prominent braces. Reframed the entrance, set the letters on the visible pier, added angled braces and a glazed leading edge, and closed the upper screen with supports, spandrels and a side return. Added mullions across the south return. |
| 03:18 and campus approaches | A trunk occupied the paved garden walk beyond the traced centerline. The reviewer found ten trunk or palm intrusions across mapped road widths. Removed junction planting and repositioned the remaining trees, shrubs, canopy supports and palms. The exported base-ring check now reports zero intrusions. |
| 03:48 | The R&D B sign was obscured and the glazed entrance read as a blank wall. Adjusted the viewing direction and vegetation, added segmented doors, framing, canopy supports and landscaping. Left the center bay open at the mapped approach. |
| 05:16–05:45 | Added rock profiles and red 自强不息 and 厚德载物 lettering, parking stalls and vehicles, shelter supports, curb stripes and the branching stepping stones. The bays and shrub at the fork were moved clear of the road and path. |
| 06:29 | The exhibit mouth was too tall and empty. Lowered the elliptical profile, formed the flared reveal, added paired glazed doors, pulls, directory marks and the 力合微智慧物联生态馆 title. |
| 06:58–07:10 | The first lobby view omitted the mint doors and cropped the mission lettering. Angled the doors, added the motif, shifted the lettering, curved the gallery corner, added downlights and revised the camera. The lift halls have bronze surrounds, buttons, floor discs, notices and planters. A notice-board loop reused the floor index, producing a 5 on the first-floor sign. Separated the indices, rendered the lift and lobby again and repeated both import checks. |
| Ramp and east passage | Shortened the inner ramp rail at the turn. Restored undercroft clipping for the renamed slab, ground mass and glazing. These corrections preserve the frozen approach edges and probe tolerances. |

The independent reviewer rechecked the revised 16 pairs and the affected code, verified both file hashes and reran the trunk test. All ten original road-width conflicts were resolved. The review found no remaining blocker among the reported defects.

## Verification

The unchanged [clearance code](clearance.py) tests mesh triangles at intervals up to 2 cm. It uses three downward support locations and the original 0.78 × 0.46 × 0.40 m torso with 0.24 m belly height. The lift translates during vertical checks. The graph remains connected. Both reimports have finite coordinates, valid mesh data, equal bounds and matching triangle counts.

| Check | Edges | Poses | Support locations | Flags |
| --- | ---: | ---: | ---: | ---: |
| Generated model | 263 | 69,837 | 209,511 | 0 |
| Reopened BLEND | 263 | 69,837 | 209,511 | 0 |
| Imported GLB | 263 | 69,837 | 209,511 | 0 |

Each export has 194 meshes and 540,625 triangles. The maximum detected support step is 0.15 m against the 0.16 m limit. [Supplementary verification](verify_trunks.py) checks 139 trunk and palm bases against the widths of 61 mapped road or path centerlines. This additional test covers tree bases only.

Blender reported a denied write to the external desktop thumbnail cache during save. The project, exported GLB and all 17 rendered PNGs were written successfully. The reimport tests read the actual files back from disk.

## Limits

Dimensions are estimates constrained by the frozen route. Room depths, workstation counts, the offset of the vestibule logo, deck and canopy proportions, upper facade bays, roof equipment and vehicle placement have no survey control. Plant crowns and vehicle bodies are simplified. Signage uses modeled outlines and approximate fonts. Small notices and directory marks are schematic. Door leaves are placed for passage, including the lift at rest. People, live traffic, gait dynamics and access restrictions are outside the model. The checks establish clearance along modeled edges only. Photometric calibration and material matching remain for the shading stage.

## Reproduce from this directory

The build uses the installed macOS STHeiti and Arial fonts. Text is baked into the meshes in both deliverables. The extraction scripts use FFmpeg, and the sheet uses Pillow.

```sh
python3 extract_round2.py
python3 extract_round2.py views
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python reconstruct_scene.py
/opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_scene.py
python3 comparison.py
python3 verify_trunks.py
```
