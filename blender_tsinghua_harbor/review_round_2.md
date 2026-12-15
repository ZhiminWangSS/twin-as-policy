# Review 2 · Regenerated campus

## Geography and route audit · second independent pass

I compared the revised overhead and aerial renders to the labeled z19 file, vector z18 and the same-bounds z18 satellite crop. The z19 tiles display 此区域无卫星图. Only z18 supports registration here.

**Round 1 checks.** North is up, 北环大道 is south and the 352.96 m extent agrees with the crop. Inverting the manifest transform places the rotary at source pixel (630,457) and the gate near (635,332). The west and south rotary connections, road north of A/B and park links reappear. Black roof caps and junction discs have cleared. The tapered east roof fills the notch and retains the south court. The diagonal approach still needs correction below.

The revised script removes the backtrack and opens the curb at the drive crossing. The center gap is 1.60 m in the model. The new landing, stair exit, bypass and ramp are present in the geometry or graph. I found all 18 directed legs of the 117.26 m plan and independently recomputed the stored edge lengths to within 0.5 mm of rounding. The manifest reports 5,558 clear samples. That test excludes stair and lift motion, and samples two spheres along each ordinary leg. It cannot establish swept-body clearance, field accessibility or accurate timing.

**Remaining fixes**

1. The northeast diagonal cuts through the east building. Route it around the taper via z18 (786,365), (821,382), (845,410), (874,452), (898,487), then (942,564). Continue the south drive from (760,619) to the frontage near (760,635).
2. Move the western row of trunks off the service lane. Leave gaps at road crossings, including the north intersection and southeast connector. Pave the parking strip below the cars north of the garden and extend gate piers down to the ground. The aerial still clips the upper parapet.
3. A direct timestamp interpolation implies 5.1 m/s between plaza axis and Go2 and 3.8 m/s from terrace top to porch. Treat these as approximate video associations. Center the stair waypoints on treads and use a separate floor landing to remove the final 1.28 m chord. Preserve special transition labels.
4. The map does not resolve floor counts, the gate attribution, threshold dimensions or indoor tracking. Preserve those limitations alongside the calibration.

## Round 2 · Independent visual review

Compared the regenerated overview and orthographic view, then checked the entrance, Go2, hall, gate and completed atrium renders against frames 52, 23, 53, 34, 11 and 18.

- **Overview.** Pale roof caps and continuous road bends resolve the black artifacts. The upper research return still touches the top edge. Raise the camera aim in the image plane or widen framing slightly.
- **Entrance and oval hall.** The three steps, canopy framing, potted shrubs, blue mark, pink balcony recesses and lettering now read clearly. The hall view shows the separate white oval and bilingual sign. Both the hall and atrium have an unintended black tiled strip where the exterior terrace and interior floor meet at +0.42 m. Separate the overlapping surfaces. Retain the pale exterior paving across the internal asphalt spur and remove the trees intruding into frame 52’s open forecourt. Reduce glaring white glazing behind the logo and darken the door opening. Sharper reflections and a recessed inner oval rim would better match frame 53.
- **Garden threshold.** The right steps, drain, striped curbs and cooler slab bands are in view with the Go2 and clear planter gap. Fill the slim turf gap beside the drain, accent its light edging, and bring that corner closer to the lens. Foliage is fuller but the hedge still reads as a green block. Add smaller irregular leaf clusters and the small purple planter plaque visible at 02:41.
- **Gate.** The bilingual sign, hedge, road hatching and footway are identifiable. The end wall appears to float over the lawn. Extend the footing below grade, continue the pavement toward the sign and add the photographed parallel lintel reveals. More layered foliage behind the sign would help separate the silver characters from the pillars.
- **Atrium.** The brighter overhead lighting and unobstructed camera now reveal both stair turns, white fascia, metal rails and runner. The kiosk is almost hidden by the stair and an oversized plain white block dominates the foreground. Shift the kiosk toward the glazing, expose its yellow counter and canopy, reduce the foreground block, and make the outer fascia slope continuously rather than stepping with the treads. Preserve the open stair landing and route clearance.

The source supports landmark-level matching. Individual leaf geometry, floor counts and unseen interior boundaries remain approximate.

## Final changes and tests

- The northeast access lane now runs outside the tapered wing. The south drive meets the frontage. Moved verge trees, left gaps at crossings, paved the parking bays and extended the gate foundations below grade.
- The ring-to-entrance path has a dropped curb. Each modeled spiral tread has a centered waypoint, followed by a separate landing on the lobby floor. The manifest distinguishes time references from speeds, the illustrative plan from the full walk and the inferred side ramp from the filmed stairs.
- Split the marble and terrace slabs at the facade. Revised the oval rim, door glazing, gate lintels, plaza pavement, hedge texture, drain edging and plaque. Moved the yellow kiosk and reduced the foreground counter. The stair fascia follows the pitch of the flight.
- Aerial framing now uses a taller 1600 × 1260 canvas. The script projects all footprint corners at both grade and roof height plus 4 m into this camera and checks that they lie within the frame. The map camera retains a square 1280 × 1280 image, zero rotation and a 352.96 m span.
- The graph contains 124 distinct waypoints and 130 directed edges, including revisits and a four-edge ramp alternative. The 117.258 m Go2 plan comprises 18 edges. The two-height geometry test found no flags among 5,558 positions. Downward probes at all 56 modeled stair tread centers agreed with the modeled heights within 5 mm. These are internal consistency tests, not measurements against the real site.
- The GLB carries the nominal PBR colours of the procedurally shaded Blender materials. Fine noise, Cycles lighting and cameras belong to the Blender scene. Exclude the two nodes tagged `visualization_only` from collision geometry.

## Reproduction

Run from the project directory with the supplied map references and video frames in place. The comparison helper uses the host Python installation with Pillow and macOS fonts.

```sh
/opt/homebrew/bin/blender --factory-startup -b --python reconstruct_tsinghua_harbor.py
```

For a read-only check of the saved scene, GLB and manifest, run the following in a subshell.

```sh
(
  export HARBOR_VERIFY_ONLY=1
  /opt/homebrew/bin/blender --factory-startup -b --python reconstruct_tsinghua_harbor.py
)
```

The source frames establish the order of events and the visible landmarks. Neither the GCJ-02 tile coordinates nor the handheld video establish survey accuracy, exact hidden footprints, stair dimensions, floor counts, signage obscured by glare, or dynamic clearance. Verify these in the field before real-world deployment.
