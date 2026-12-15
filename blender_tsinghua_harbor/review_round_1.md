# Review 1 · Initial build

## Round 1 · Geographic and navigation review

I compared the first north-up render with the supplied labeled z19, vector z18 and matched satellite z18 crop, then projected the manifest back to z18 pixels. Both z19 layers show missing imagery. Use the z18 crop explicitly. No claim about native z19 detail can be tested.

**Registration passes at campus scale.** The 352.96 m square maps to z18 [360,125]–[1000,765]. North is up, 北环大道 lies south, the rotary maps to (630,457) and the proposed 北2门 booth to (635,332). A/B roof extents broadly agree with the map. The anchor is correctly offset from the mosaic center. The gate identification, entrances, indoor levels and sidewalk widths still need survey control.

1. **Restore road connectivity.** Grass covers the south rotary spur, parts of the west connection, the road north of A/B and the cross paths near the north gate. The −0.097 m road tops sit below turf at −0.070 to −0.005 m. Trim the lawn or raise the affected lanes. Reconnect the park paths near z18 (630,405)–(730,410) and (690,457), and keep the west and south approaches visibly joined to the ring.
2. **Fix coincident faces.** Roof fills are black and road bends have black disks. Separate roof caps from their cores and give strip junctions a single exposed surface. Check the terrace, ramp and landing seam as well.
3. **Tighten the research footprint.** The satellite shows a continuous tapered east roof near z18 (835,418)–(867,462)–(833,463). The first model leaves an abrupt notch above the east wing. Fill the wedge and align the separate northeast approach to the sloping street. Preserve the south courtyard void.
4. **Check the plan against geometry.** The 1.60 m gap between planters is ample in the model. The planned diagonal from the entry drive to the footway crosses a 0.12 m raised curb near drawing coordinates (4.91,51.3). Add a dropped section or mark an explicit step transition and validate the actual swept body at the curb, cones and boom. Check the spiral exit in 3D because the route runs below the upper treads. Keep lift transfers distinct from walkable edges and remove the 3 m backtrack from plaza axis to Go2.

## Appearance audit · initial render

Reviewed the four source sheets, individual frames 11, 23, 52 and 53, the 06:20 extraction, and all four perspective/oblique outputs.

1. **Aerial, high priority.** The roofs are solid black and dark discs puncture the streets. Separate overlapping coplanar caps and joins, restoring warm pale roofs and continuous asphalt. Pull the aerial back slightly to include the clipped research parapet.
2. **Atrium, high priority.** At 01:15 the bright, open stair, curved white fascia, chrome rail, yellow kiosk and branching floor mats are readable together. The current view is dark, largely blocked by railing and pots. Shift the camera just over the rail toward the void, looking down, brighten the atrium with broad overhead fill and clearer glazing, and add a white fascia below the curved steps.
3. **Research entrance, 06:09–06:23.** Canopy shape, three risers and planter sequence match well. The grid underside and blue letters disappear into dark glass. Brighten canopy panes, cladding and entrance reflections, add the blue angular symbol, and remove the orphaned English text at the left crop by adjusting aim. The pink return building needs more pronounced recesses and railing contrast. Add a separate northward-looking shot of the white oval, glass grid and bilingual sign seen at 02:34 and 06:16 so those landmarks can be checked.
4. **Park and paving, 02:26–02:55.** The current Go2 picture centres the avenue between two equally exposed stairs, whereas frame 23 is offset with the right stair and dark drain dominant. Move the view closer to that threshold, bias toward the right and retain the robot. Cool the pink-white paving toward light grey, broaden the graphite bands and vary stone colour subtly. Break up the repeated faceted crowns with finer foliage, slender branching, staggered heights and denser planting in the background. Preserve the clear central gap.
5. **Gate, 04:00–04:28.** Check the gate at eye height. The aerial shows sparse surroundings, detached-looking sign walls and hatching across the verge. Ground the sign with a hedge, align the yellow crosshatching to asphalt, and retain a clear pedestrian bypass. No independent floor-count confirmation is possible from the cropped video elevations.

## Implemented after review

The regenerated plan separates caps and road joins, reopens the buried approaches, fills the eastern wedge, adds the dropped curb and removes the Go2 backtrack. The revised cameras cover the hall and gate, and show the right drain at the garden threshold. The atrium has overhead fill, clearer glass and white stair edges. Recessed balconies, paving, canopy and landscaping were revised.

An additional geometry probe during the render flagged an unsupported landing seam, intersecting vegetation and fixtures, and curb and stepping-stone edges. The script now supports the landing, moves those obstructions, beds the stepping stones, and carries the footway through the gate. A subsequent Blender mesh pass sampled 5,558 points without a flag. These local edits are included in the final regeneration. Stairs and lift remain explicit special transitions.
