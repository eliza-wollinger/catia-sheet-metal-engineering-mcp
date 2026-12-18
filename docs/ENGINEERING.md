# Engineering model and assumptions

All calculations work on supplied numerical inputs independently of CATIA.

## Bend and blank development

Let t be thickness, R the inside radius, K the neutral-axis distance from inside surface divided by t, and θ the rotation from straight in radians.

- Neutral radius: R + Kt
- Bend allowance (BA): θ(R + Kt)
- Outside setback (OSSB): (R + t) tan(θ/2)
- Bend deduction: 2 OSSB − BA
- Nominal outer-fiber engineering strain: (1 − K)t / (R + Kt)
- Developed length: sum of straight tangent lengths + sum of BAs

Use tangent lengths, not virtual-sharp outside dimensions. The limits exclude 0° and 180° to avoid degenerate geometry. K-factor depends on actual material, tooling and process; obtain it from qualified bend data. The neutral-layer approximation is not a forming-limit criterion. Bend deduction gets ill-conditioned near 180°; hems and closed bends are out of scope.

The blank assumes constant width, parallel transverse bend axes and no stretched or drawn areas. Its bend zones represent the neutral-axis development, not the actual die contact or heat-affected zone.

## Hole and process screening

Round hole coordinates are measured from the lower-left of a rectangular blank. Checks use minimum edge clearance measured from the hole perimeter and pairwise clear material ligament. Bend-line clearance is measured from the hole perimeter to its transverse bend centerline. The required clearance must cover the actual process zone if applicable. The caller supplies project-specific ratios, not universal standards. A passing result means only that these explicit checks passed. The DXF tool checks containment, overlap and any supplied bend-line clearance, not production rules. R12 is unitless: import as millimetres. CUT is outline + circular cutouts; BEND is a reference layer, never a cutting path.

## Structural and joining screening

For a constant rectangular cantilever under a static transverse tip force P, width b, thickness t and span L:

- I = bt³/12
- nominal root bending stress = PL(t/2)/I
- linear elastic tip deflection = PL³/(3EI)
- nominal yield ratio = calculated stress / supplied yield strength

The beam approximation ignores holes, folds, stress concentrations, shell action, joints, fatigue, buckling and dynamic loads. A large predicted displacement or reaching yield invalidates the linear elastic assumption. The 5%-of-span message is a screening heuristic, not an acceptance threshold.

Bearing stress = load / (fastener count × hole diameter × thickness), assuming identical equally loaded fasteners.
Spot-weld nominal shear = load / (weld count × π × nugget diameter²/4), assuming identical nugget cross sections and direct equal shear.

No allowable values are assumed. Real joints may fail by shear, bearing, tear-out, net section, pullout, peel, fatigue, load redistribution or process-related defects. Validate with approved design standards, test data, qualified simulation and engineering review.

## Mass

Mass estimate = net developed surface area × thickness × density, using a conversion of 1 mm³ = 10⁻⁹ m³. The caller must subtract cutouts from area for a net estimate. Constant thickness is assumed; thinning and coating are ignored.

## Geometry adapter

The GSD analytic bend skin uses tangent lines plus a trimmed circle through three calculated points, joined and extruded across width. A CATIA update can fail for geometry, tolerance, version or license reasons. Verify circle trim sense, continuity, intended normal, measured radius and area in the CATIA UI. The generated pad sketch has coordinate-defined geometry, not a fully constrained production sketch. No CATIA material, native bend table, native flat-pattern or surface simulation is generated.

COM measurement area is translated from m² to mm². Verify the release's measurement units against a known test geometry before using the readings. Any release-specific difference must be corrected in the adapter.
