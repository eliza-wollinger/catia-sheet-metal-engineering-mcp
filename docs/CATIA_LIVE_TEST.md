# Live CATIA V5 qualification

This checklist is deliberately manual. The automated suite does not instantiate CATIA.

## Preparation

1. Install the server on a Windows computer with a compatible CATIA V5 license.
2. Open CATIA in the same interactive Windows session as the MCP client.
3. Use a new disposable CATPart. Do not use a production model.
4. Configure the server with `CATIA_ENABLE_WRITES=0` initially. Call `get_capabilities`, `get_catia_status`, `list_documents`, then `inspect_part` using the exact active document name.
5. Confirm the CAD write guard rejects mutations. Set `CATIA_ENABLE_WRITES=1` in the MCP configuration, restart the client, and explicitly authorize each change. Never blindly retry a failure.

## Test A — elementary surface

Replace `Part1.CATPart` below with the actual returned document name. Every writing call requires `confirm: true` after human approval.

| Tool | Arguments (excluding document, confirm) |
| --- | --- |
| create_geometrical_set | set_name: TestGeometry |
| create_point | set_name: TestGeometry; name: P1; location: {x_mm:0,y_mm:0,z_mm:0} |
| create_point | set_name: TestGeometry; name: P2; location: {x_mm:40,y_mm:0,z_mm:0} |
| create_line | set_name: TestGeometry; name: Edge; start_point: P1; end_point: P2 |
| extrude_surface | set_name: TestGeometry; name: Skin; profile: Edge; direction: {x:0,y:1,z:0}; length_mm: 50 |
| measure_geometry | set_name: TestGeometry; feature: Skin; quantity: area |
| extract_boundary | set_name: TestGeometry; name: SkinBoundary; surface: Skin |
| offset_surface | set_name: TestGeometry; name: OffsetSkin; surface: Skin; offset_mm: 1.5; reverse: false |
| thicken_surface | set_name: TestGeometry; surface: Skin; body_name: SheetSolid; thickness_mm: 1.5; reverse: false |

Acceptance checks: feature names exist, CATIA update succeeds, skin area is 2,000 mm², point distance is 40 mm, thickness is 1.5 mm on the intended side. Inspect features visually and measure against CATIA's native UI; verify no changes outside the intended set/body.

## Test B — bent mounting bracket skin

On a fresh disposable CATPart create geometrical set `BentBracket`, then:

```json
{
  "document": "PART_NAME_FROM_STATUS",
  "set_name": "BentBracket",
  "name": "Bracket",
  "leg1_mm": 40,
  "leg2_mm": 25,
  "inside_radius_mm": 2,
  "bend_angle_deg": 90,
  "width_mm": 50,
  "confirm": true
}
```

Call `create_ideal_bend_skin`. Check the inner profile: first leg is horizontal, bend turns 90° toward +Z, second leg is vertical, and the tangent arc has a 2 mm radius. Verify `Bracket_PROFILE` has total inner-skin length 65 + π = 68.1416 mm and `Bracket_SKIN` has area about 3,407.08 mm². If arc sense or join is wrong, stop; inspect the failed feature with CATIA and correct the adapter for the installed release. Do not claim a successful bend if the shape is not as intended. Thicken only after confirming normal direction.

## Test C — flat plate with mounting holes

On a third disposable CATPart, call `create_flat_plate`:

```json
{
  "document": "PART_NAME_FROM_STATUS",
  "body_name": "MountingPlate",
  "length_mm": 100,
  "width_mm": 50,
  "thickness_mm": 1.5,
  "holes": [
    {"x_mm": 15, "y_mm": 15, "diameter_mm": 6},
    {"x_mm": 85, "y_mm": 35, "diameter_mm": 6}
  ],
  "confirm": true
}
```

Check the body and sketch, two open through holes and 1.5 mm thickness using CATIA's UI. If the sketch update reports disconnected endpoints, adapt the sketch connection constraints for the release; do not label this case as passed. This is a coordinate-based Part Design plate, not a native sheet metal wall.

## Record qualification

Record CATIA release, service pack, available workbenches, Python/pywin32 version, tool results, measured dimensions, errors and any code changes. Qualify each tool independently. No result counts as live-verified until the geometry and dimensions have been inspected. Save or discard the test CATParts manually.
